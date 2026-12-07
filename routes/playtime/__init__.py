"""
Playtime Routes Registry
Central registration point for all playtime-related route blueprints.

This module provides a unified interface for registering all playtime-related routes
with the main Flask application, ensuring proper organization and maintainability.
"""

from .track_playtime import register_track_playtime_routes
from .session_playtime import register_session_playtime_routes
from .ad_playtime import register_ad_playtime_routes
from .listening_routes import register_listening_playtime_routes


def register_all_playtime_routes(app):
    """
    Register all playtime route blueprints with the Flask app.
    
    Args:
        app: Flask application instance
        
    Returns:
        None
    """
    # Legacy monolith playtime endpoint (library.js → POST /track/<id>/playtime)
    register_listening_playtime_routes(app)

    # Register track playtime routes (/playtime/track/*)
    register_track_playtime_routes(app)
    
    # Register session playtime routes (/playtime/session/*)
    register_session_playtime_routes(app)
    
    # Register ad playtime routes (/playtime/ad/*)
    register_ad_playtime_routes(app)
    
    print("✅ All playtime routes registered successfully")


def get_playtime_route_info():
    """
    Get information about all registered playtime routes.
    
    Returns:
        dict: Dictionary containing route information
    """
    return {
        'listening_playtime': {
            'prefix': '/',
            'routes': [
                '/track/<int:track_id>/playtime',
            ],
            'methods': ['POST'],
            'auth_required': True,
            'economic_impact': True,
            'supported_actions': ['commit'],
            'blockchain_integration': True,
        },
        'track_playtime': {
            'prefix': '/playtime/track',
            'routes': [
                '/playtime/track/<int:track_id>/start',
                '/playtime/track/<int:track_id>/update',
                '/playtime/track/<int:track_id>/complete',
                '/playtime/track/<int:track_id>/stats'
            ],
            'methods': ['POST', 'GET'],
            'auth_required': True,
            'economic_impact': True,
            'supported_actions': ['start', 'update', 'complete', 'stats'],
            'blockchain_integration': True
        },
        'session_playtime': {
            'prefix': '/playtime/session',
            'routes': [
                '/playtime/session/<int:session_id>/start',
                '/playtime/session/<int:session_id>/update',
                '/playtime/session/<int:session_id>/complete',
                '/playtime/session/<int:session_id>/stats'
            ],
            'methods': ['POST', 'GET'],
            'auth_required': True,
            'economic_impact': True,
            'supported_actions': ['start', 'update', 'complete', 'stats'],
            'blockchain_integration': True
        },
        'ad_playtime': {
            'prefix': '/playtime/ad',
            'routes': [
                '/playtime/ad/<int:campaign_id>/start',
                '/playtime/ad/<int:campaign_id>/update',
                '/playtime/ad/<int:campaign_id>/complete',
                '/playtime/ad/<int:campaign_id>/stats'
            ],
            'methods': ['POST', 'GET'],
            'auth_required': True,
            'economic_impact': True,
            'supported_actions': ['start', 'update', 'complete', 'stats'],
            'blockchain_integration': True
        }
    }


def validate_playtime_routes():
    """
    Validate that all playtime routes are properly configured.
    
    Returns:
        tuple: (is_valid, errors)
    """
    errors = []
    
    try:
        route_info = get_playtime_route_info()
        
        # Validate each route group
        for route_group, info in route_info.items():
            if not info.get('prefix'):
                errors.append(f"{route_group}: Missing URL prefix")
            
            if not info.get('routes'):
                errors.append(f"{route_group}: No routes defined")
            
            if not info.get('methods'):
                errors.append(f"{route_group}: No HTTP methods defined")
            
            if not info.get('auth_required'):
                errors.append(f"{route_group}: Authentication not required")
            
            if not info.get('economic_impact'):
                errors.append(f"{route_group}: Economic impact not specified")
        
        return len(errors) == 0, errors
        
    except Exception as e:
        return False, [f"Validation error: {str(e)}"]
