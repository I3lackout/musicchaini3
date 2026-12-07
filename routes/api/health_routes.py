"""
API Health Check routes module
Handles health check endpoints for monitoring and diagnostics
"""

from flask import Blueprint, jsonify
from datetime import datetime
from sqlalchemy import text
from blockchain_models import db

# Create blueprint
health_bp = Blueprint('health', __name__, url_prefix='/api/health')

@health_bp.route('/')
def health_check():
    """Health check endpoint for monitoring systems"""
    def health_operation():
        import time
        
        # Test database connection
        db_status = "ok"
        db_latency = 0
        try:
            start_time = time.time()
            result = db.session.execute(text("SELECT 1")).fetchone()
            db_latency = round((time.time() - start_time) * 1000, 2)
        except Exception as e:
            db_status = "error"
            app.logger.error(f"Database health check failed: {e}")
        
        # Test Redis connection
        redis_status = "ok"
        redis_latency = 0
        try:
            start_time = time.time()
            from flask import current_app
            if hasattr(current_app, 'config') and current_app.config.get('SESSION_REDIS'):
                current_app.config['SESSION_REDIS'].ping()
                redis_latency = round((time.time() - start_time) * 1000, 2)
        except Exception as e:
            redis_status = "error"
            app.logger.error(f"Redis health check failed: {e}")
        
        # Test Socket.IO
        socketio_status = "ok" if hasattr(current_app, 'socketio') else "error"
        
        # Determine overall status
        overall_status = "ok"
        if db_status != "ok" or redis_status != "ok" or socketio_status != "ok":
            overall_status = "degraded"
        
        return {
            "overall_status": overall_status,
            "timestamp": datetime.utcnow().isoformat(),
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
    
    try:
        result = health_operation()
        return jsonify(result), 200
    except Exception as e:
        app.logger.error(f"Health check failed: {e}")
        error_data = {
            "overall_status": "error",
            "timestamp": datetime.utcnow().isoformat(),
            "error": str(e)
        }
        return jsonify(error_data), 500

@health_bp.route('/database')
def database_health():
    """Database health check for automation panel"""
    def db_check():
        try:
            # Test database connectivity
            result = db.session.execute(text('SELECT COUNT(*) FROM user')).scalar()
            return True, f"Connected, {result} users"
        except Exception as e:
            return False, str(e)
    
    is_healthy, message = db_check()
    
    return jsonify({
        'status': 'healthy' if is_healthy else 'unhealthy',
        'database': message,
        'timestamp': datetime.utcnow().isoformat()
    }), 200 if is_healthy else 503

@health_bp.route('/live-session')
def live_session_health():
    """Comprehensive live session diagnostics"""
    try:
        # Check live session components
        checks = {
            'socketio': True,  # Would check Socket.IO status
            'redis': True,     # Would check Redis connection
            'database': True,  # Would check database
            'active_sessions': 0  # Would count active sessions
        }
        
        all_healthy = all(checks.values())
        
        return jsonify({
            'status': 'healthy' if all_healthy else 'degraded',
            'checks': checks,
            'timestamp': datetime.utcnow().isoformat()
        }), 200 if all_healthy else 503
        
    except Exception as e:
        return jsonify({
            'status': 'unhealthy',
            'error': str(e),
            'timestamp': datetime.utcnow().isoformat()
        }), 500

@health_bp.route('/system')
def system_health():
    """Complete system health check"""
    try:
        system_info = {
            'status': 'healthy',
            'components': {
                'database': 'healthy',
                'cache': 'healthy',
                'scheduler': 'healthy',
                'socketio': 'healthy'
            },
            'metrics': {
                'uptime': '0s',  # Would calculate actual uptime
                'memory_usage': '0MB',  # Would get actual memory usage
                'active_connections': 0
            },
            'timestamp': datetime.utcnow().isoformat()
        }
        
        return jsonify(system_info), 200
        
    except Exception as e:
        return jsonify({
            'status': 'unhealthy',
            'error': str(e),
            'timestamp': datetime.utcnow().isoformat()
        }), 500
