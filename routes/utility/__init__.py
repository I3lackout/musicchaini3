"""
Utility routes registration module
Handles registration of utility-related blueprints (burn, exchange, admin)
"""

import logging
import os

logger = logging.getLogger(__name__)


def register_utility_routes(app):
    """
    Register utility routes with the Flask app.
    
    Args:
        app: Flask application instance
        
    Returns:
        bool: True if registration successful, False otherwise
    """
    try:
        from .utility_routes import utility_bp
        app.register_blueprint(utility_bp)
        logger.info("✅ Utility routes registered successfully")
    except Exception as e:
        logger.error(f"❌ Failed to register utility routes: {str(e)}")
        return False

    try:
        from .error_routes import error_bp
        app.register_blueprint(error_bp)
        logger.info("✅ Utility error routes registered successfully")
    except Exception as e:
        logger.error(f"❌ Failed to register utility error routes: {str(e)}")
        return False

    return True


def get_utility_route_info():
    """
    Get information about utility routes.
    
    Returns:
        dict: Dictionary containing utility route information
    """
    return {
        'name': 'Utility System',
        'prefix': '',
        'routes': [
            '/burn/itc',
            '/convert_mccc_to_itc',
            '/convert_mcc_to_itc',
            '/exchange/mccc-to-itc/quote',
            '/admin/tokenomics',
            '/aia/exchange',
            '/advertising-exchange',
            '/itc_exchange'
        ],
        'methods': ['GET', 'POST'],
        'description': 'Token burning, currency exchanges, and admin utilities'
    }


def validate_utility_routes():
    """
    Validate utility routes configuration.
    
    Returns:
        tuple: (is_valid, errors)
    """
    errors = []
    
    try:
        from .utility_routes import utility_bp
        
        # Check if blueprint exists
        if not utility_bp:
            errors.append("Utility blueprint not found")
            return False, errors
            
        # Check if blueprint has required routes
        required_routes = [
            '/burn/itc',
            '/convert_mccc_to_itc',
            '/exchange/mccc-to-itc/quote',
            '/admin/tokenomics'
        ]
        
        blueprint_rules = [str(rule) for rule in utility_bp.deferred_functions]
        
        for route in required_routes:
            if not any(route in rule for rule in blueprint_rules):
                errors.append(f"Required route '{route}' not found in utility blueprint")
        
        return len(errors) == 0, errors
        
    except ImportError as e:
        errors.append(f"Failed to import utility routes: {str(e)}")
        return False, errors
    except Exception as e:
        errors.append(f"Validation error: {str(e)}")
        return False, errors


# Export functions
__all__ = ['register_utility_routes', 'get_utility_route_info', 'validate_utility_routes']
