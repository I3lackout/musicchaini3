"""
Advertising routes registration module
Handles registration of all advertising-related blueprints
"""

import logging

logger = logging.getLogger(__name__)


def register_advertising_routes(app):
    """
    Register advertising routes with the Flask app.
    
    Args:
        app: Flask application instance
        
    Returns:
        bool: True if registration successful, False otherwise
    """
    try:
        from .advertising_routes import advertising_bp
        if advertising_bp.name in app.blueprints:
            logger.debug("Advertising blueprint already registered — skipping")
            return True
        app.register_blueprint(advertising_bp)
        logger.info("✅ Advertising routes registered successfully")
        return True
    except Exception as e:
        logger.error(f"❌ Failed to register advertising routes: {str(e)}")
        return False


def get_advertising_route_info():
    """
    Get information about advertising routes.
    
    Returns:
        dict: Dictionary containing advertising route information
    """
    return {
        'name': 'Advertising System',
        'prefix': '/advertising',
        'routes': [
            '/settings',
            '/create',
            '/import',
            '/media/<filename>',
            '/manage',
            '/view/<campaign_id>',
            '-discovery',
            '-active/<campaign_id>',
            '/limit-status',
            '/record/<campaign_id>',
            '/rate/<campaign_id>',
            '/ratings/<campaign_id>',
            '/aia/<view_id>',
            '',  # Main advertising page
            '-settings',
            '-create',
            '-manage',
            '/aia/exchange',
            '-exchange'
        ],
        'methods': ['GET', 'POST'],
        'description': 'Advertising campaigns, settings, media management, and AIA exchanges'
    }


def validate_advertising_routes():
    """
    Validate advertising routes configuration.
    
    Returns:
        tuple: (is_valid, errors)
    """
    errors = []
    
    try:
        from .advertising_routes import advertising_bp
        
        # Check if blueprint exists
        if not advertising_bp:
            errors.append("Advertising blueprint not found")
            return False, errors
            
        # Check if blueprint has required routes
        required_routes = [
            '/settings',
            '/create',
            '/manage',
            '/view/<campaign_id>',
            '/rate/<campaign_id>',
            '/aia/<view_id>'
        ]
        
        blueprint_rules = [str(rule) for rule in advertising_bp.deferred_functions]
        
        for route in required_routes:
            if not any(route in rule for rule in blueprint_rules):
                errors.append(f"Required route '{route}' not found in advertising blueprint")
        
        return len(errors) == 0, errors
        
    except ImportError as e:
        errors.append(f"Failed to import advertising routes: {str(e)}")
        return False, errors
    except Exception as e:
        errors.append(f"Validation error: {str(e)}")
        return False, errors


# Export functions
__all__ = ['register_advertising_routes', 'get_advertising_route_info', 'validate_advertising_routes']
