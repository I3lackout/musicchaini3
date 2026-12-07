#!/usr/bin/env python3
"""
Health Check Endpoint for MusicChain-iThree
Returns JSON with system status for debugging
"""

import os
import sys
import time
import json
from datetime import datetime

# Add the current directory to Python path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

def check_database():
    """Check database connectivity and latency"""
    try:
        from app import app, db
        
        with app.app_context():
            start_time = time.time()
            
            # Simple database query
            result = db.session.execute(db.text("SELECT 1")).fetchone()
            
            latency_ms = round((time.time() - start_time) * 1000, 2)
            
            return {
                "status": "ok",
                "latency_ms": latency_ms,
                "message": "Database connection successful"
            }
    except Exception as e:
        return {
            "status": "error",
            "error": str(e),
            "message": "Database connection failed"
        }

def check_redis():
    """Check Redis connectivity if available"""
    try:
        import redis
        
        # Try to connect to Redis (adjust host/port as needed)
        r = redis.Redis(host='localhost', port=6380, db=0, socket_connect_timeout=2)
            
        start_time = time.time()
        r.ping()
        latency_ms = round((time.time() - start_time) * 1000, 2)
            
        return {
            "status": "ok",
            "latency_ms": latency_ms,
            "message": "Redis connection successful"
        }
    except ImportError:
        return {
            "status": "not_available",
            "message": "Redis not installed"
        }
    except Exception as e:
        return {
            "status": "error",
            "error": str(e),
            "message": "Redis connection failed"
        }

def check_socket_io():
    """Check Socket.IO server status"""
    try:
        # Check if Socket.IO process is running
        # This is a basic check - you may need to adjust based on your setup
        import subprocess
            
        try:
            # Check for Socket.IO server processes
            result = subprocess.run(['pgrep', '-f', 'socketio_server'], 
                                  capture_output=True, text=True)
            
            if result.returncode == 0:
                return {
                    "status": "ok",
                    "message": "Socket.IO server running"
                }
            else:
                # Also check for musicchaini3 service which includes Socket.IO
                result = subprocess.run(['pgrep', '-f', 'musicchaini3'], 
                                      capture_output=True, text=True)
                if result.returncode == 0:
                    return {
                        "status": "ok",
                        "message": "Socket.IO server running (integrated)"
                    }
                else:
                    return {
                        "status": "error",
                        "message": "Socket.IO server not running"
                    }
        except FileNotFoundError:
            return {
                "status": "unknown",
                "message": "Cannot check Socket.IO status (pgrep not available)"
            }
    except Exception as e:
        return {
            "status": "error",
            "error": str(e),
            "message": "Socket.IO status check failed"
        }

def get_version():
    """Get application version"""
    try:
        # Try to read version from a VERSION file or git
        version_file = os.path.join(os.path.dirname(__file__), 'VERSION')
        
        if os.path.exists(version_file):
            with open(version_file, 'r') as f:
                return f.read().strip()
        else:
            # Fallback to timestamp
            return datetime.now().strftime('%Y-%m-%d.%H')
    except Exception:
        return "unknown"

def main():
    """Main health check endpoint"""
    
    # Run all checks
    db_status = check_database()
    redis_status = check_redis()
    socket_status = check_socket_io()
    version = get_version()
    
    # Determine overall status
    overall_status = "ok"
    if db_status["status"] != "ok":
        overall_status = "degraded"
    if socket_status["status"] == "error":
        overall_status = "degraded"
    if redis_status["status"] == "error":
        overall_status = "degraded"
    
    # Build response
    health_response = {
        "overall_status": overall_status,
        "timestamp": datetime.now().isoformat(),
        "version": version,
        "database": db_status,
        "redis": redis_status,
        "socket_io": socket_status,
        "environment": os.environ.get('FLASK_ENV', 'development')
    }
    
    # Return JSON response
    print("Content-Type: application/json")
    print()
    print(json.dumps(health_response, indent=2))

if __name__ == '__main__':
    main()
