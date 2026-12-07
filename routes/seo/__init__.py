"""
SEO routes module
Handles SEO-optimized routes for MusicChain including artist pages and rankings
"""

from flask import Blueprint
import logging

logger = logging.getLogger(__name__)

# Import SEO blueprints
from .artist_routes import artist_bp
from .ranking_routes import ranking_bp
from .sitemap_routes import sitemap_bp


def register_seo_routes(app):
    """
    Register all SEO-related blueprints with the Flask app.
    
    Args:
        app: Flask application instance
        
    Returns:
        bool: True if registration successful, False otherwise
    """
    try:
        # Register artist blueprint
        app.register_blueprint(artist_bp)
        logger.info("✅ Artist SEO blueprint registered")
        
        # Register ranking blueprint
        app.register_blueprint(ranking_bp)
        logger.info("✅ Ranking SEO blueprint registered")
        
        # Register sitemap blueprint
        app.register_blueprint(sitemap_bp)
        logger.info("✅ Sitemap blueprint registered")
        
        logger.info("✅ All SEO routes registered successfully")
        return True
        
    except Exception as e:
        logger.error(f"Failed to register SEO routes: {str(e)}")
        return False


def get_seo_route_info():
    """
    Get information about SEO routes.
    
    Returns:
        dict: Dictionary containing SEO route information
    """
    return {
        'name': 'SEO System',
        'artist_routes': {
            'name': 'Artist SEO Routes',
            'prefix': '/artist',
            'routes': [
                '/<username>',
            ],
            'methods': ['GET'],
            'description': 'SEO-optimized artist profile pages with Schema.org structured data'
        },
        'ranking_routes': {
            'name': 'Ranking SEO Routes',
            'prefix': '/ranking',
            'routes': [
                '/top-artists',
                '/top-tracks',
                '/top-earners',
                '/rising-artists',
            ],
            'methods': ['GET'],
            'description': 'SEO-optimized ranking pages for top artists, tracks, earners, and rising talent'
        }
    }
