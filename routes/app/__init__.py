"""Mobile app gateway routes (/app)."""

from .mobile_app_routes import mobile_app_bp, register_mobile_app_routes

__all__ = ["mobile_app_bp", "register_mobile_app_routes"]
