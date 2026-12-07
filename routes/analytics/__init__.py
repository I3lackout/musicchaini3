"""
Analytics Routes Module
Handles comprehensive analytics for MusicChain platform
Analytics package initialization
"""

from .track_analytics import track_analytics_bp
from .user_analytics import user_analytics_bp
from .tinteractions.tinteraction_analytics import tinteraction_analytics_bp

__all__ = ['track_analytics_bp', 'user_analytics_bp', 'tinteraction_analytics_bp']
