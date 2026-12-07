#!/usr/bin/env python3
"""
Test script for Live Session Economics System
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app import app, db
from models import User, LiveSession
from live_session_economics import (
    initialize_viewer_resources, 
    update_viewer_resources,
    settle_viewer_resources,
    get_session_economics_summary,
    get_viewer_resource_status
)

def test_economics_system():
    """Test the live session economics system"""
    with app.app_context():
        print("🧪 Testing Live Session Economics System")
        print("=" * 50)
        
        # Create test user and session
        test_user = User.query.filter_by(username='testuser').first()
        if not test_user:
            print("❌ Test user not found. Creating test user...")
            test_user = User(
                username='testuser',
                email='test@example.com',
                sia_balance=100.0,
                sia_fuel_balance=50.0,
                sia_gas_balance=25.0
            )
            db.session.add(test_user)
            db.session.commit()
            print("✅ Test user created")
        
        # Create test session
        test_session = LiveSession.query.filter_by(title='Test Economics Session').first()
        if not test_session:
            print("🎥 Creating test session...")
            test_session = LiveSession(
                title='Test Economics Session',
                description='Testing economics system',
                host_id=test_user.id,
                is_active=True
            )
            db.session.add(test_session)
            db.session.commit()
            print("✅ Test session created")
        
        print(f"\n📊 Session ID: {test_session.id}")
        print(f"👤 User ID: {test_user.id}")
        
        # Test 1: Initialize viewer resources
        print("\n1️⃣ Testing viewer resource initialization...")
        try:
            viewer_resource = initialize_viewer_resources(test_session.id, test_user.id)
            if viewer_resource:
                print(f"✅ Viewer resource initialized:")
                print(f"   MCCC Rate: {viewer_resource.mccc_rate}")
                print(f"   Fuel Rate: {viewer_resource.fuel_rate}")
                print(f"   Gas Rate: {viewer_resource.gas_rate}")
            else:
                print("❌ Failed to initialize viewer resources")
        except Exception as e:
            print(f"❌ Error initializing resources: {e}")
        
        # Test 2: Update viewer resources
        print("\n2️⃣ Testing viewer resource updates...")
        try:
            deltas = update_viewer_resources(test_session.id, test_user.id, watch_time_seconds=60)
            if deltas:
                print(f"✅ Resource deltas calculated:")
                print(f"   MCCC: {deltas.get('mccc', 0)}")
                print(f"   Fuel: {deltas.get('fuel', 0)}")
                print(f"   Gas: {deltas.get('gas', 0)}")
            else:
                print("❌ Failed to update viewer resources")
        except Exception as e:
            print(f"❌ Error updating resources: {e}")
        
        # Test 3: Get session economics summary
        print("\n3️⃣ Testing session economics summary...")
        try:
            summary = get_session_economics_summary(test_session.id)
            if summary:
                print(f"✅ Session summary:")
                print(f"   Current Viewers: {summary.get('current_viewers', 0)}")
                print(f"   Total MCCC Generated: {summary.get('total_mccc_generated', 0)}")
                print(f"   Avg Fuel Rate: {summary.get('avg_fuel_rate', 0)}")
                print(f"   Avg Gas Rate: {summary.get('avg_gas_rate', 0)}")
            else:
                print("❌ Failed to get session summary")
        except Exception as e:
            print(f"❌ Error getting summary: {e}")
        
        # Test 4: Get viewer resource status
        print("\n4️⃣ Testing viewer resource status...")
        try:
            status = get_viewer_resource_status(test_session.id, test_user.id)
            if status:
                print(f"✅ Viewer status:")
                print(f"   Session Duration: {status.get('session_duration_seconds', 0)}s")
                print(f"   Total MCCC Consumed: {status.get('total_mccc_consumed', 0)}")
                print(f"   Total Fuel Consumed: {status.get('total_fuel_consumed', 0)}")
                print(f"   Total Gas Consumed: {status.get('total_gas_consumed', 0)}")
            else:
                print("❌ Failed to get viewer status")
        except Exception as e:
            print(f"❌ Error getting status: {e}")
        
        # Test 5: Settle viewer resources
        print("\n5️⃣ Testing viewer resource settlement...")
        try:
            result = settle_viewer_resources(test_session.id, test_user.id)
            if result:
                print(f"✅ Resources settled:")
                print(f"   MCCC Settled: {result.get('mccc_settled', 0)}")
                print(f"   Fuel Settled: {result.get('fuel_settled', 0)}")
                print(f"   Gas Settled: {result.get('gas_settled', 0)}")
                print(f"   Blockchain Block: {result.get('blockchain_block', False)}")
            else:
                print("❌ Failed to settle resources")
        except Exception as e:
            print(f"❌ Error settling resources: {e}")
        
        print("\n🎉 Economics system test completed!")
        
        # Clean up test data
        print("\n🧹 Cleaning up test data...")
        try:
            from live_session_economics import ViewerResource, SessionEconomics
            ViewerResource.query.filter_by(session_id=test_session.id, user_id=test_user.id).delete()
            SessionEconomics.query.filter_by(session_id=test_session.id).delete()
            db.session.commit()
            print("✅ Test data cleaned up")
        except Exception as e:
            print(f"❌ Error cleaning up: {e}")

if __name__ == "__main__":
    test_economics_system()
