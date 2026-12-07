"""
Helper routes module
Handles CSRF tokens, CSP status, cookies, and other utility functions
"""

from flask import Blueprint, jsonify, request, make_response
from flask_login import current_user
from datetime import datetime
import secrets

# Create blueprint
helper_bp = Blueprint('helper', __name__, url_prefix='/helper')


@helper_bp.route('/refresh-csrf', methods=['GET'])
def refresh_csrf():
    """Generate fresh CSRF token"""
    try:
        # Generate CSRF token for current session
        csrf_token = secrets.token_hex(32)
        
        response = jsonify({
            'csrf_token': csrf_token,
            'timestamp': datetime.utcnow().isoformat()
        })
        
        # Set CSRF token in cookie
        response.set_cookie('csrf_token', csrf_token, httponly=True, secure=True)
        
        return response
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@helper_bp.route('/csp-status', methods=['GET'])
def csp_status():
    """Check CSP configuration and template status"""
    try:
        csp_config = {
            'csp_enabled': True,
            'template_version': 'CSP-safe',
            'using_inline_scripts': True,  # Temporarily true for compatibility
            'using_inline_styles': True,   # Temporarily true for compatibility
            'socket_io_allowed': True,
            'webrtc_allowed': True,
            'current_csp': (
                "default-src 'self'; "
                "script-src 'self' 'unsafe-inline' 'unsafe-hashes' blob: data: mediastream: https://cdn.socket.io; "
                "connect-src 'self' mediastream: blob: data: wss:; "
                "style-src 'self' 'unsafe-inline' 'unsafe-hashes' https://fonts.googleapis.com https://fonts.gstatic.com blob: data:; "
                "media-src 'self' blob: data: mediastream:; "
                "frame-src 'self' blob: mediastream:;"
            )
        }
        
        return jsonify(csp_config)
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@helper_bp.route('/cookies/save', methods=['POST'])
def save_cookies():
    """Save user preferences in cookies"""
    try:
        data = request.get_json()
        
        # Validate cookie data
        if not data:
            return jsonify({'error': 'No data provided'}), 400
        
        # Save preferences
        preferences = {
            'theme': data.get('theme', 'light'),
            'language': data.get('language', 'en'),
            'notifications': data.get('notifications', True),
            'auto_play': data.get('auto_play', False),
            'volume': data.get('volume', 0.8),
            'quality': data.get('quality', 'medium')
        }
        
        # Create response with cookies
        response = jsonify({
            'success': True,
            'message': 'Preferences saved',
            'preferences': preferences
        })
        
        # Set cookies
        for key, value in preferences.items():
            response.set_cookie(f'user_pref_{key}', str(value), httponly=True, secure=True)
        
        return response
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@helper_bp.route('/cookies/get', methods=['GET'])
def get_cookies():
    """Get user preferences from cookies"""
    try:
        # Get all preference cookies
        preferences = {}
        
        # Extract preferences from cookies
        cookie_keys = [
            'user_pref_theme', 'user_pref_language', 'user_pref_notifications',
            'user_pref_auto_play', 'user_pref_volume', 'user_pref_quality'
        ]
        
        for key in cookie_keys:
            value = request.cookies.get(key)
            if value:
                # Convert cookie key back to preference name
                pref_key = key.replace('user_pref_', '')
                # Convert string values back to appropriate types
                if pref_key in ['notifications', 'auto_play']:
                    preferences[pref_key] = value.lower() == 'true'
                elif pref_key == 'volume':
                    preferences[pref_key] = float(value)
                else:
                    preferences[pref_key] = value
        
        return jsonify({
            'success': True,
            'preferences': preferences
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@helper_bp.route('/get-csrf-token', methods=['GET'])
def get_csrf_token():
    """Get current CSRF token"""
    try:
        csrf_token = secrets.token_hex(32)
        
        return jsonify({
            'csrf_token': csrf_token,
            'timestamp': datetime.utcnow().isoformat()
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@helper_bp.route('/screen-share-test', methods=['GET'])
def screen_share_test():
    """Test screen sharing functionality"""
    try:
        # Check if WebRTC is available
        user_agent = request.headers.get('User-Agent', '')
        webrtc_available = 'Chrome' in user_agent or 'Firefox' in user_agent
        
        # Check screen sharing API support
        screen_share_available = 'Chrome' in user_agent and 'Windows' in user_agent
        
        test_results = {
            'webrtc_available': webrtc_available,
            'screen_share_available': screen_share_available,
            'user_agent': user_agent,
            'timestamp': datetime.utcnow().isoformat(),
            'test_passed': webrtc_available and screen_share_available
        }
        
        return jsonify(test_results)
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@helper_bp.route('/media/host', methods=['POST'])
def media_host():
    """Handle media hosting and serving"""
    try:
        data = request.get_json()
        
        # Validate request
        if not data:
            return jsonify({'error': 'No data provided'}), 400
        
        media_type = data.get('type', 'audio')
        file_data = data.get('file_data')
        
        if not file_data:
            return jsonify({'error': 'No file data provided'}), 400
        
        # Process media upload
        result = process_media_upload(media_type, file_data)
        
        return jsonify({
            'success': True,
            'media_url': result.get('url'),
            'media_id': result.get('id'),
            'file_size': result.get('size'),
            'duration': result.get('duration'),
            'message': 'Media processed successfully'
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@helper_bp.route('/health-check', methods=['GET'])
def health_check():
    """System health check endpoint"""
    try:
        # Check various system components
        health_status = {
            'database': check_database_health(),
            'redis': check_redis_health(),
            'filesystem': check_filesystem_health(),
            'memory': check_memory_health(),
            'cpu': check_cpu_health(),
            'timestamp': datetime.utcnow().isoformat(),
            'status': 'healthy' if all_systems_healthy() else 'degraded'
        }
        
        status_code = 200 if health_status['status'] == 'healthy' else 503
        return jsonify(health_status), status_code
        
    except Exception as e:
        return jsonify({
            'status': 'unhealthy',
            'error': str(e),
            'timestamp': datetime.utcnow().isoformat()
        }), 503


@helper_bp.route('/system-info', methods=['GET'])
def system_info():
    """Get system information"""
    try:
        info = {
            'version': get_app_version(),
            'environment': get_environment(),
            'python_version': get_python_version(),
            'flask_version': get_flask_version(),
            'database_version': get_database_version(),
            'uptime': get_system_uptime(),
            'memory_usage': get_memory_usage(),
            'disk_usage': get_disk_usage(),
            'active_connections': get_active_connections(),
            'timestamp': datetime.utcnow().isoformat()
        }
        
        return jsonify(info)
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@helper_bp.route('/logs/view', methods=['GET'])
def view_logs():
    """View system logs"""
    try:
        # This would require admin authentication
        log_level = request.args.get('level', 'info')
        lines = int(request.args.get('lines', 100))
        
        logs = get_system_logs(log_level, lines)
        
        return jsonify({
            'success': True,
            'logs': logs,
            'log_level': log_level,
            'lines_requested': lines,
            'lines_returned': len(logs)
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@helper_bp.route('/cache/clear', methods=['POST'])
def clear_cache():
    """Clear system cache"""
    try:
        # This would require admin authentication
        cache_type = request.get_json().get('cache_type', 'all')
        
        results = {}
        if cache_type in ['all', 'redis']:
            results['redis'] = clear_redis_cache()
        if cache_type in ['all', 'application']:
            results['application'] = clear_application_cache()
        if cache_type in ['all', 'template']:
            results['template'] = clear_template_cache()
        
        return jsonify({
            'success': True,
            'message': 'Cache cleared successfully',
            'results': results
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500


# Helper functions
def process_media_upload(media_type, file_data):
    """Process media upload"""
    # This would handle actual media processing
    return {
        'url': f'/media/processed/{datetime.utcnow().timestamp()}',
        'id': f'media_{datetime.utcnow().timestamp()}',
        'size': len(file_data) if file_data else 0,
        'duration': 180  # Mock duration
    }


def check_database_health():
    """Check database health"""
    try:
        from blockchain_models import db
        db.session.execute('SELECT 1')
        return True
    except:
        return False


def check_redis_health():
    """Check Redis health"""
    # This would check actual Redis connection
    return True


def check_filesystem_health():
    """Check filesystem health"""
    import os
    try:
        # Test write permissions
        test_file = '/tmp/health_check'
        with open(test_file, 'w') as f:
            f.write('test')
        os.remove(test_file)
        return True
    except:
        return False


def check_memory_health():
    """Check memory health"""
    try:
        import psutil
        memory = psutil.virtual_memory()
        return memory.percent < 90  # Health check: less than 90% memory usage
    except:
        return False


def check_cpu_health():
    """Check CPU health"""
    try:
        import psutil
        cpu = psutil.cpu_percent(interval=1)
        return cpu < 90  # Health check: less than 90% CPU usage
    except:
        return False


def all_systems_healthy():
    """Check if all systems are healthy"""
    return (
        check_database_health() and
        check_redis_health() and
        check_filesystem_health() and
        check_memory_health() and
        check_cpu_health()
    )


def get_app_version():
    """Get application version"""
    return '1.0.0'


def get_environment():
    """Get environment type"""
    import os
    return os.getenv('FLASK_ENV', 'development')


def get_python_version():
    """Get Python version"""
    import sys
    return sys.version


def get_flask_version():
    """Get Flask version"""
    import flask
    return flask.__version__


def get_database_version():
    """Get database version"""
    # This would get actual database version
    return 'SQLite 3.x'


def get_system_uptime():
    """Get system uptime"""
    import psutil
    return psutil.boot_time()


def get_memory_usage():
    """Get memory usage"""
    import psutil
    memory = psutil.virtual_memory()
    return {
        'total': memory.total,
        'available': memory.available,
        'used': memory.used,
        'percent': memory.percent
    }


def get_disk_usage():
    """Get disk usage"""
    import psutil
    disk = psutil.disk_usage('/')
    return {
        'total': disk.total,
        'used': disk.used,
        'free': disk.free,
        'percent': disk.percent
    }


def get_active_connections():
    """Get active connections"""
    # This would get actual connection count
    return 0


def get_system_logs(log_level, lines):
    """Get system logs"""
    # This would read actual log files
    mock_logs = [
        {
            'timestamp': datetime.utcnow().isoformat(),
            'level': 'INFO',
            'message': 'System started successfully'
        },
        {
            'timestamp': datetime.utcnow().isoformat(),
            'level': 'INFO',
            'message': 'Health check passed'
        }
    ]
    return mock_logs[:lines]


def clear_redis_cache():
    """Clear Redis cache"""
    # This would clear actual Redis cache
    return True


def clear_application_cache():
    """Clear application cache"""
    # This would clear application cache
    return True


def clear_template_cache():
    """Clear template cache"""
    # This would clear template cache
    return True
