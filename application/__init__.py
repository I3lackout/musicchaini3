"""
MusicChain application kernel package.

Single deterministic bootstrap for Economic VM, CFCM, audit, thermodynamics,
and Flask route registration. Replaces scattered import-time initialization.
"""

from application.bootstrap import create_app, init_runtime_services

__all__ = ["create_app", "init_runtime_services"]
