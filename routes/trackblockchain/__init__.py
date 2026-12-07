"""
Track-Blockchain Routes Module
Provides track blockchain operations, snapshots, metrics, and blockchain data management.

This module handles:
- Track blockchain snapshot creation and management
- Blockchain data visualization and statistics
- Track metrics and progression tracking
- Blockchain validation and integrity checks
- Administrative blockchain operations
"""

import logging

from .trackblockchain import (
    TrackBlockchainService,
    register_trackblockchain_routes,
    blockchain_overview,
    track_blockchain_data,
    create_blockchain_snapshot,
    get_track_blockchain_metrics,
    get_blockchain_statistics,
    validate_blockchain
)

logger = logging.getLogger(__name__)


def register_all_trackblockchain_routes(app):
    """
    Register all track-blockchain routes with the Flask app.
    
    Args:
        app: Flask application instance
        
    Returns:
        bool: True if registration successful, False otherwise
    """
    try:
        register_trackblockchain_routes(app)
        logger.info("✅ Track-blockchain routes registered successfully")
        return True
    except Exception as e:
        logger.error(f"Failed to register track-blockchain routes: {str(e)}")
        return False


def get_trackblockchain_route_info():
    """
    Get information about track-blockchain route configuration.
    
    Returns:
        dict: Dictionary containing route information
    """
    return {
        'name': 'Track-Blockchain System',
        'prefix': '/trackblockchain',
        'routes': [
            '/overview',
            '/data',
            '/api/create-snapshot',
            '/api/track-metrics/<int:track_id>',
            '/api/blockchain-stats',
            '/api/validate-chain'
        ],
        'methods': ['GET', 'POST'],
        'description': 'Track blockchain operations, snapshots, metrics, and data management',
        'features': [
            'Blockchain snapshot creation',
            'Track metrics and progression',
            'Blockchain data visualization',
            'Administrative operations',
            'Chain validation',
            'Statistics and analytics'
        ]
    }


def validate_trackblockchain_routes():
    """
    Validate that track-blockchain routes are properly configured.
    
    Returns:
        tuple: (is_valid, errors)
    """
    errors = []
    
    try:
        # Check if main routes exist
        required_routes = [
            'blockchain_overview',
            'track_blockchain_data',
            'create_blockchain_snapshot',
            'get_track_blockchain_metrics',
            'get_blockchain_statistics',
            'validate_blockchain'
        ]
        
        for route_name in required_routes:
            if route_name not in globals():
                errors.append(f"Missing route: {route_name}")
        
        # Check if TrackBlockchainService is available
        if 'TrackBlockchainService' not in globals():
            errors.append("TrackBlockchainService class not found")
        
        return len(errors) == 0, errors
        
    except Exception as e:
        return False, [f"Validation error: {str(e)}"]


# Export main functions and classes
__all__ = [
    'register_all_trackblockchain_routes',
    'get_trackblockchain_route_info',
    'validate_trackblockchain_routes',
    'TrackBlockchainService',
    'blockchain_overview',
    'track_blockchain_data',
    'create_blockchain_snapshot',
    'get_track_blockchain_metrics',
    'get_blockchain_statistics',
    'validate_blockchain'
]
