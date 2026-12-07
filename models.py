"""
Legacy ``models`` shim — re-exports ``blockchain_models`` for outsourced route modules.
"""

from blockchain_models import *  # noqa: F401,F403

try:
    from blockchain_models import db
except ImportError:
    from extensions import db  # noqa: F401
