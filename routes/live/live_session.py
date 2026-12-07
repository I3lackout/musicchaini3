
# Add at the end of app.py
# from live_session_viewer_routes import *  # Temporarily disabled due to circular import
from flask import request, jsonify
from flask_login import login_required, current_user
from datetime import datetime, timezone
from blockchain_models import LiveSession, LiveSessionViewerResource

@csrf.exempt
@app.route("/api/live_session/<int:session_id>/interact", methods=["POST"])
@api_login_required
def api_live_session_interact(session_id):
    """Process viewer interactions (love, boost, tip) with blockchain integration"""
    from live_session_economics import process_interaction
    
    session_obj = LiveSession.query.get(session_id)
    if not session_obj or not session_obj.is_active:
        return jsonify({"error": "Session not found or not active"}), 404
    
    # Prevent host from interacting with their own session
    if session_obj.host_id == current_user.id:
        return jsonify({"error": "Host cannot send interactions to their own session"}), 403
    
    try:
        data = request.get_json()
        if not data:
            app.logger.error("No JSON data received in interact request")
            return jsonify({"error": "No JSON data received"}), 400
            
        # Log complete request data for debugging
        app.logger.info(f"🔍 Complete request data: {data}")
        app.logger.info(f"🔍 Request headers: {dict(request.headers)}")
            
        interaction_type = data.get("interaction_type")
        resource_type = data.get("resource_type", "MCCC")
        amount = data.get("amount")  # Don't set default here
        multiplier = data.get("multiplier", 1)  # Default multiplier is 1
        message = data.get("message", "")
            
        # Log parsed values
        app.logger.info(f"🔍 Parsed values: interaction_type={interaction_type}, resource_type={resource_type}, amount={amount}, multiplier={multiplier}, message={message}")
        
        # Convert multiplier to Decimal
        try:
            multiplier = Decimal(str(multiplier))
        except (ValueError, TypeError):
            multiplier = Decimal('1')
        
        app.logger.info(f"🎯 Interaction request: user={current_user.id}, session={session_id}, type={interaction_type}, resource={resource_type}, amount={amount}, multiplier={multiplier}")
        
        if interaction_type not in ["love", "boost", "tip"]:
            app.logger.error(f"Invalid interaction type: {interaction_type}")
            return jsonify({"error": "Invalid interaction type"}), 400
        
        # Check user balances before processing
        app.logger.info(f"💰 User balances before interaction: MCCC={current_user.mccc_balance}, FUEL={current_user.fuel_balance}, GAS={current_user.gas_balance}")
        
        # Process interaction with economics system
        try:
            app.logger.info("🔄 Calling process_interaction function...")
            result = process_interaction(
                session_id=session_id,
                user_id=current_user.id,
                interaction_type=interaction_type,
                resource_type=resource_type,
                amount=amount,
                multiplier=multiplier,
                message=message
            )
            app.logger.info(f"✅ process_interaction returned: {result}")
        except ValueError as e:
            # Handle insufficient balance errors
            error_msg = str(e)
            app.logger.error(f"ValueError in interaction: {error_msg}")
            return jsonify({
                "error": error_msg,
                "success": False,
                "requires_resources": True
            }), 400
        except Exception as e:
            # Handle other errors
            app.logger.error(f"Unexpected error in interaction: {e}")
            return jsonify({
                "error": "Failed to process interaction - system error",
                "success": False
            }), 500
        
        app.logger.info(f"🔄 Process interaction result: {result}")
        
        if result:
            return jsonify({
                "success": True,
                "message": f"{interaction_type.title()} sent successfully!",
                "blockchain_block": True,
                "mccc_delta": 0.0,
                "fuel_delta": 0.0,
                "gas_delta": 0.0
            })
        else:
            return jsonify({
                "error": "Failed to process interaction - insufficient balance or system error"
            }), 400
    
    except Exception as e:
        import traceback
        app.logger.error(f"Error processing interaction: {str(e)}")
        app.logger.error(f"Exception type: {type(e).__name__}")
        app.logger.error(f"Traceback: {traceback.format_exc()}")
        return jsonify({"error": f"Failed to process interaction: {str(e)}"}), 500

@csrf.exempt
@app.route("/api/live_session/<int:session_id>/viewer/join", methods=["POST"])
@api_login_required
def api_live_session_viewer_join(session_id):
    """Register viewer joining the session and start resource tracking"""
    from live_session_economics import initialize_viewer_resources
    
    session_obj = LiveSession.query.get(session_id)
    if not session_obj or not session_obj.is_active:
        return jsonify({"error": "Session not found or not active"}), 404
    
    try:
        # Initialize viewer resources
        viewer_resource = initialize_viewer_resources(session_id, current_user.id)
        if viewer_resource:
            return jsonify({
                "success": True,
                "message": "Joined session successfully",
                "resource_tracking": True,
                "mccc_rate": float(viewer_resource.mccc_rate),
                "fuel_rate": float(viewer_resource.fuel_rate),
                "gas_rate": float(viewer_resource.gas_rate)
            })
        else:
            return jsonify({
                "success": True,
                "message": "Joined session successfully",
                "resource_tracking": False
            })
    
    except Exception as e:
        app.logger.error(f"Error initializing viewer resources: {str(e)}")
        return jsonify({"error": "Failed to join session"}), 500

@app.route("/api/live_session/<int:session_id>/viewer/leave", methods=["POST"])
@api_login_required
def api_live_session_viewer_leave(session_id):
    """Register viewer leaving the session and settle resources"""
    from live_session_economics import update_viewer_resources, update_host_resources, settle_viewer_resources
    
    try:
        # Update viewer resources for disconnect (create blockchain block)
        resource_deltas = update_viewer_resources(session_id, current_user.id, is_disconnect=True, create_block=True)
        if resource_deltas:
            # Settle viewer resources
            settle_viewer_resources(session_id, current_user.id)
            
            session_obj = LiveSession.query.get(session_id)
            if session_obj and session_obj.host_id != current_user.id:
                # Update host resources based on viewer leaving
                update_host_resources(session_id)
            
            return jsonify({
                "success": True,
                "message": "Left session successfully",
                "resource_deltas": {
                    "mccc": float(resource_deltas.get('mccc', 0)),
                    "fuel": float(resource_deltas.get('fuel', 0)),
                    "gas": float(resource_deltas.get('gas', 0))
                },
                "blockchain_block": True
            })
        else:
            return jsonify({
                "success": True,
                "message": "Left session successfully",
                "resource_tracking": False
            })
    
    except Exception as e:
        app.logger.error(f"Error settling viewer resources: {str(e)}")
        return jsonify({"error": "Failed to leave session properly"}), 500

@csrf.exempt
@app.route("/api/live_session/<int:session_id>/economics")
@login_required
def api_live_session_economics(session_id):
    """Get economics summary for the session"""
    from live_session_economics import get_session_economics_summary, get_viewer_resource_status
    
    session_obj = LiveSession.query.get(session_id)
    if not session_obj:
        return jsonify({"error": "Session not found"}), 404
    
    try:
        # Get session economics summary
        session_summary = get_session_economics_summary(session_id)
        
        # Get user's resource status
        user_resources = get_viewer_resource_status(session_id, current_user.id)
        
        # Get current user balances for client-side validation
        user_balances = {
            'mccc': float(current_user.mccc_balance or 0),
            'fuel': float(current_user.fuel_balance or 0),
            'gas': float(current_user.gas_balance or 0)
        }
        
        # Debug logging
        app.logger.info(f"Economics API - User {current_user.id} balances: MCCC={user_balances['mccc']}, FUEL={user_balances['fuel']}, GAS={user_balances['gas']}")
        
        return jsonify({
            "success": True,
            "economics": session_summary,
            "user_resources": user_resources,
            "user_balances": user_balances,
            "is_host": session_obj.host_id == current_user.id
        })
    
    except Exception as e:
        app.logger.error(f"Error fetching session economics: {str(e)}")
        return jsonify({"error": "Failed to fetch economics data"}), 500

        
"""
Live Session Routes Module
Handles live streaming sessions, health checks, and real-time interactions
"""

from flask import Blueprint, jsonify, request, current_app
from flask_login import login_required, current_user
from datetime import datetime, timezone
from sqlalchemy import text

from app import utc_now_naive
from blockchain_models import db

# Create blueprint
live_session_bp = Blueprint('live_session', __name__, url_prefix='/live')

@live_session_bp.route('/test_automation')
def test_automation():
    """Test automation status without authentication"""
    try:
        # Set environment variable for remote OBS testing
        import os
        os.environ['OBS_REMOTE_HOST'] = '152.53.122.73'
        
        from automation_api import check_obs_connection, check_content_pipeline, check_monitoring_system, check_database_connection
        
        status = {
            'obs': check_obs_connection(),
            'pipeline': check_content_pipeline(),
            'monitoring': check_monitoring_system(),
            'database': check_database_connection(),
            'api_connected': True,
            'suite_running': False  # Set to False since automation_suite might not be available
        }
        
        return jsonify(status)
        
    except Exception as e:
        return jsonify({
            'obs': False,
            'pipeline': False,
            'monitoring': False,
            'database': False,
            'api_connected': False,
            'suite_running': False,
            'error': str(e)
        }), 500

@live_session_bp.route("/api/health/live-session")
def live_session_health():
    """Comprehensive live session diagnostics"""
    try:
        diagnostics = {
            "server": True,
            "database": False,
            "timestamp": utc_now_naive().isoformat(),
            "live_sessions_active": 0,
            "viewer_connections": 0,
            "obs_connection": False,
            "pipeline_active": False,
            "monitoring_active": False
        }

        # Database check
        try:
            from sqlalchemy import text
            db.session.execute(text("SELECT 1"))
            diagnostics["database"] = True
        except Exception as e:
            diagnostics["database_error"] = str(e)

        # Get active live sessions (if tracking is available)
        try:
            # This would need to be implemented based on your session tracking
            # For now, return placeholder values
            pass
        except:
            pass

        # OBS connection status (would need OBS WebSocket integration)
        try:
            # Placeholder - would check actual OBS WebSocket connection
            pass
        except:
            pass

        return jsonify(diagnostics), 200

    except Exception as e:
        current_app.logger.error(f"Live session health check failed: {e}")
        return {
            "server": True,
            "database": False,
            "error": str(e),
            "timestamp": utc_now_naive().isoformat()
        }, 500

@live_session_bp.route('/dashboard/live')
def dashboard_live():
    """Dedicated live metrics dashboard page with cached data"""
    title = "MusicChain - Live Metricz"
    
    try:
        # Fetch global metrics data (cached from live_metrics_global endpoint logic)
        now = utc_now_naive()
        current_hour = now.replace(minute=0, second=0, microsecond=0)
        current_day = now.replace(hour=0, minute=0, second=0, microsecond=0)
        
        # Get current minute stats
        current_minute_snapshot = db.session.query(MetricSnapshotSecond)\
            .order_by(MetricSnapshotSecond.timestamp.desc())\
            .first()
        
        # Get last minute stats
        last_minute_time = now - timedelta(minutes=1)
        last_minute_snapshot = db.session.query(MetricSnapshotSecond)\
            .filter(MetricSnapshotSecond.timestamp >= last_minute_time)\
            .filter(MetricSnapshotSecond.timestamp < last_minute_time + timedelta(minutes=1))\
            .order_by(MetricSnapshotSecond.timestamp.desc())\
            .first()
        
        # Get current hour stats
        current_hour_snapshot = db.session.query(MetricSnapshotSecond)\
            .filter(MetricSnapshotSecond.timestamp >= current_hour)\
            .order_by(MetricSnapshotSecond.timestamp.desc())\
            .first()
        
        # Get last hour stats
        last_hour_time = current_hour - timedelta(hours=1)
        last_hour_snapshot = db.session.query(MetricSnapshotSecond)\
            .filter(MetricSnapshotSecond.timestamp >= last_hour_time)\
            .filter(MetricSnapshotSecond.timestamp < last_hour_time + timedelta(hours=1))\
            .order_by(MetricSnapshotSecond.timestamp.desc())\
            .first()
        
        # Get current day stats
        current_day_snapshot = db.session.query(MetricSnapshotSecond)\
            .filter(MetricSnapshotSecond.timestamp >= current_day)\
            .order_by(MetricSnapshotSecond.timestamp.desc())\
            .first()
        
        # Get last day stats
        last_day_time = current_day - timedelta(days=1)
        last_day_snapshot = db.session.query(MetricSnapshotSecond)\
            .filter(MetricSnapshotSecond.timestamp >= last_day_time)\
            .filter(MetricSnapshotSecond.timestamp < last_day_time + timedelta(days=1))\
            .order_by(MetricSnapshotSecond.timestamp.desc())\
            .first()
        
        return render_template(
            'dashboard_live.html',
            title=title,
            current_minute_snapshot=current_minute_snapshot,
            last_minute_snapshot=last_minute_snapshot,
            current_hour_snapshot=current_hour_snapshot,
            last_hour_snapshot=last_hour_snapshot,
            current_day_snapshot=current_day_snapshot,
            last_day_snapshot=last_day_snapshot
        )
        
    except Exception as e:
        current_app.logger.error(f"Error loading live dashboard: {e}")
        return render_template('error.html', error=str(e)), 500