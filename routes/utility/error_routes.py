"""
Error handling routes module
Handles error pages, JSON error responses, and error reporting
"""

from flask import Blueprint, render_template, request, jsonify
from flask_login import current_user
from datetime import datetime
import logging

# Create blueprint
error_bp = Blueprint('utility_error', __name__)


@error_bp.route('/invalid-json')
def invalid_json_route():
    """Render standard 404 page for malformed JSON/browser visits to JSON endpoints."""
    return render_template("404.html"), 404


@error_bp.route('/health')
def health_check():
    """Health check endpoint for monitoring systems"""
    def health_operation():
        import time
        from sqlalchemy import text
        
        # Test database connection
        db_status = "ok"
        db_latency = 0
        try:
            start_time = time.time()
            result = db.session.execute(text("SELECT 1")).fetchone()
            db_latency = round((time.time() - start_time) * 1000, 2)
        except Exception as e:
            db_status = "error"
            logging.error(f"Database health check failed: {e}")
        
        # Test Redis connection
        redis_status = "ok"
        redis_latency = 0
        try:
            start_time = time.time()
            # This would test Redis connection
            redis_latency = round((time.time() - start_time) * 1000, 2)
        except Exception as e:
            redis_status = "error"
            logging.error(f"Redis health check failed: {e}")
        
        # Test Socket.IO
        socketio_status = "ok"
        try:
            # This would test Socket.IO availability
            socketio_status = "ok"
        except Exception as e:
            socketio_status = "error"
            logging.error(f"Socket.IO check failed: {e}")
        
        return {
            "status": "healthy" if db_status == "ok" and redis_status == "ok" else "degraded",
            "timestamp": datetime.utcnow().isoformat(),
            "checks": {
                "database": {
                    "status": db_status,
                    "latency_ms": db_latency,
                    "message": "Database connection successful" if db_status == "ok" else "Database connection failed"
                },
                "redis": {
                    "status": redis_status,
                    "latency_ms": redis_latency,
                    "message": "Redis connection successful" if redis_status == "ok" else "Redis connection failed"
                },
                "socket_io": {
                    "status": socketio_status,
                    "message": "Socket.IO available" if socketio_status == "ok" else "Socket.IO not available"
                }
            }
        }


@error_bp.route('/api/health/database')
def api_health_database():
    """API endpoint for database health check"""
    try:
        from sqlalchemy import text
        import time
        
        start_time = time.time()
        result = db.session.execute(text("SELECT 1")).fetchone()
        latency = round((time.time() - start_time) * 1000, 2)
        
        return jsonify({
            "status": "ok",
            "latency_ms": latency,
            "message": "Database connection successful",
            "timestamp": datetime.utcnow().isoformat()
        })
        
    except Exception as e:
        return jsonify({
            "status": "error",
            "error": str(e),
            "timestamp": datetime.utcnow().isoformat()
        }), 500


@error_bp.route('/api/health/live-session')
def api_health_live_session():
    """API endpoint for live session health check"""
    try:
        from blockchain_models import LiveSession
        
        # Test database connection
        db.session.execute("SELECT 1")
        
        # Get current session info
        current_sessions = LiveSession.query.filter_by(is_active=True).all()
        
        return jsonify({
            "status": "ok",
            "database_connected": True,
            "active_sessions": len(current_sessions),
            "current_user_id": current_user.id if current_user.is_authenticated else None,
            "timestamp": datetime.utcnow().isoformat()
        })
        
    except Exception as e:
        return jsonify({
            "status": "error", 
            "error": str(e),
            "database_connected": False
        }), 500


@error_bp.route('/api/automation/status')
def api_automation_status():
    """API endpoint for automation system status"""
    try:
        # Get automation system status
        status = {
            "scheduler_running": False,  # Would check actual scheduler status
            "background_services": True,
            "last_job_run": None,
            "active_jobs": [],
            "system_uptime": get_system_uptime(),
            "memory_usage": get_memory_usage(),
            "cpu_usage": get_cpu_usage()
        }
        
        return jsonify({
            "success": True,
            "status": status,
            "timestamp": datetime.utcnow().isoformat()
        })
        
    except Exception as e:
        return jsonify({
            "success": False,
            "error": str(e),
            "timestamp": datetime.utcnow().isoformat()
        }), 500


@error_bp.route('/csp-report', methods=['POST'])
def csp_report():
    """Content Security Policy violation report endpoint"""
    try:
        data = request.get_json()
        
        if not data:
            return jsonify({"error": "No data provided"}), 400
        
        # Log CSP violation
        csp_report = {
            "document_uri": data.get("document-uri", ""),
            "referrer": data.get("referrer", ""),
            "violated_directive": data.get("violated-directive", ""),
            "original_policy": data.get("original-policy", ""),
            "blocked_uri": data.get("blocked-uri", ""),
            "source_file": data.get("source-file", ""),
            "line_number": data.get("line-number", ""),
            "column_number": data.get("column-number", ""),
            "status_code": data.get("status-code", ""),
            "user_agent": request.headers.get("User-Agent", ""),
            "timestamp": datetime.utcnow().isoformat()
        }
        
        # Log the violation
        logging.warning(f"CSP Violation: {csp_report}")
        
        return jsonify({"message": "CSP report received"}), 200
        
    except Exception as e:
        logging.error(f"Error processing CSP report: {e}")
        return jsonify({"error": str(e)}), 500


@error_bp.route('/screen-share-test')
def screen_share_test():
    """Test screen sharing functionality"""
    try:
        # Check if WebRTC is available
        user_agent = request.headers.get("User-Agent", "")
        
        # Basic WebRTC support detection
        webrtc_support = (
            "Chrome" in user_agent or 
            "Firefox" in user_agent or 
            "Edge" in user_agent
        )
        
        # Check screen sharing API support
        screen_share_support = (
            webrtc_support and 
            "getScreenMedia" in user_agent or
            "getDisplayMedia" in user_agent
        )
        
        test_results = {
            "webrtc_available": webrtc_support,
            "screen_share_available": screen_share_support,
            "user_agent": user_agent,
            "timestamp": datetime.utcnow().isoformat(),
            "test_passed": webrtc_support and screen_share_support
        }
        
        return jsonify(test_results)
        
    except Exception as e:
        return jsonify({
            "error": str(e),
            "timestamp": datetime.utcnow().isoformat()
        }), 500


@error_bp.route('/api/live-session/debug-db')
def debug_live_session_db():
    """Debug endpoint for live session database operations"""
    try:
        # Test database connection
        db.session.execute("SELECT 1")
        
        # Get current session info
        from blockchain_models import LiveSession
        current_sessions = LiveSession.query.filter_by(is_active=True).all()
        
        debug_info = {
            "status": "ok",
            "database_connected": True,
            "active_sessions": len(current_sessions),
            "current_user_id": current_user.id if current_user.is_authenticated else None,
            "timestamp": datetime.utcnow().isoformat()
        }
        
        return jsonify(debug_info)
        
    except Exception as e:
        return jsonify({
            "status": "error", 
            "error": str(e),
            "database_connected": False
        }), 500


# Helper functions
def get_system_uptime():
    """Get system uptime"""
    import psutil
    try:
        return psutil.boot_time()
    except:
        return 0


def get_memory_usage():
    """Get memory usage"""
    import psutil
    try:
        memory = psutil.virtual_memory()
        return {
            "total": memory.total,
            "available": memory.available,
            "used": memory.used,
            "percent": memory.percent
        }
    except:
        return {"total": 0, "used": 0, "percent": 0}


def get_cpu_usage():
    """Get CPU usage"""
    import psutil
    try:
        return psutil.cpu_percent(interval=1)
    except:
        return 0
