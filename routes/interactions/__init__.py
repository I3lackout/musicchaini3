"""
Interaction Routes Registry
Central registration point for all interaction route blueprints.

This module provides a unified interface for registering all interaction-related routes
with the main Flask application, ensuring proper organization and maintainability.
"""

from .profile_interactions import register_profile_interaction_routes
from .track_interactions import register_track_interaction_routes
from .session_interactions import register_session_interaction_routes
from .ad_interactions import register_ad_interaction_routes


def register_all_interaction_routes(app):
    """
    Register all interaction route blueprints with the Flask app.
    
    Args:
        app: Flask application instance
        
    Returns:
        None
    """
    # Register profile interaction routes (/interact/*)
    register_profile_interaction_routes(app)
    
    # Register track interaction routes (/pinteraction/*)
    register_track_interaction_routes(app)
    
    # Register session interaction routes (/api/live-sessions/*)
    register_session_interaction_routes(app)
    
    # Register ad interaction routes (/advertising/*)
    register_ad_interaction_routes(app)
    
    print("✅ All interaction routes registered successfully")


def get_interaction_route_info():
    """
    Get information about all registered interaction routes.
    
    Returns:
        dict: Dictionary containing route information
    """
    return {
        'profile_interactions': {
            'prefix': '/interact',
            'routes': [
                '/interact/cuddle/<int:to_user_id>',
                '/interact/boost/<int:to_user_id>',
                '/interact/peek/<int:to_user_id>',
                '/interact/mindblown/<int:to_user_id>',
                '/interact/collabwish/<int:to_user_id>',
                '/interact/<int:user_id>'
            ],
            'methods': ['POST'],
            'auth_required': True,
            'economic_impact': True
        },
        'track_interactions': {
            'prefix': '/pinteraction',
            'routes': [
                '/pinteraction/<string:interaction_type>',
                '/pinteraction/<string:interaction_type>/<int:user_id>'
            ],
            'methods': ['POST'],
            'auth_required': True,
            'economic_impact': True,
            'supported_interactions': ['like', 'boost', 'follow', 'download', 'comment', 'love']
        },
        'session_interactions': {
            'prefix': '/api/live-sessions',
            'routes': [
                '/api/live-sessions/<int:session_id>/interactions',
                '/api/live-sessions/<int:session_id>/interact'
            ],
            'methods': ['POST'],
            'auth_required': True,
            'economic_impact': True,
            'supported_interactions': ['love', 'boost', 'tip'],
            'blockchain_integration': True
        },
        'ad_interactions': {
            'prefix': '/advertising',
            'routes': [
                '/advertising/aia/<int:view_id>',
                '/advertising/aia/exchange',
                '/advertising/record/<int:campaign_id>',
                '/advertising/rate/<int:campaign_id>',
                '/advertising/ratings/<int:campaign_id>',
                '/advertising/limit-status'
            ],
            'methods': ['POST', 'GET'],
            'auth_required': True,
            'economic_impact': True,
            'supported_interactions': ['view', 'rate', 'aia_exchange'],
            'blockchain_integration': True,
            'aia_points_system': True
        }
    }


def validate_interaction_routes():
    """
    Validate that all interaction routes are properly configured.
    
    Returns:
        tuple: (is_valid, errors)
    """
    errors = []
    
    try:
        route_info = get_interaction_route_info()
        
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


# Export the main registration function
__all__ = ['register_all_interaction_routes', 'get_interaction_route_info', 'validate_interaction_routes']
