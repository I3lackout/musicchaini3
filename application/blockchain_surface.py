"""
Replace broken monolith blockchain handlers at startup (legacy app.py).

Monolith ``I3lockchain_view`` references removed ORM columns; ``track_blockchain``
renders templates that require ``live_313`` blueprint endpoints.
"""

from __future__ import annotations

import logging
from importlib import import_module

logger = logging.getLogger(__name__)

# endpoint name -> (module, attribute)
_MONOLITH_VIEW_PATCHES = (
    ("I3lockchain_view", "routes.blockchain.i3lockchain_routes", "I3lockchain_view"),
    ("track_blockchain", "routes.trackblockchain.trackblockchain", "track_blockchain"),
)


def apply_blockchain_surface_patches(app) -> int:
    patched = 0
    view_functions = app.view_functions

    for endpoint, module_path, attr in _MONOLITH_VIEW_PATCHES:
        if endpoint not in view_functions:
            continue
        try:
            module = import_module(module_path)
            view = getattr(module, attr)
            view_functions[endpoint] = view
            patched += 1
            logger.info(
                "Blockchain surface: patched %s -> %s.%s",
                endpoint,
                module_path,
                attr,
            )
        except Exception as exc:
            logger.warning(
                "Blockchain surface: could not patch %s (%s.%s): %s",
                endpoint,
                module_path,
                attr,
                exc,
            )

    if not getattr(app, "_mc_i3ank_treasury_embed", False):
        app.context_processor(_inject_i3ank_on_treasury)
        app._mc_i3ank_treasury_embed = True
        logger.info("Blockchain surface: I³ank embed injected on /musicchainiThree")

    return patched


def _inject_i3ank_on_treasury():
    """Monolith treasury view does not pass ``i3ank``, so the embed stays hidden."""
    from flask import request

    path = (request.path or "").rstrip("/") or "/"
    if path != "/musicchainiThree":
        return {}
    try:
        from extensions import db
        from musicchain.core.i3ank_engine import load_i3ank_payload

        return {"i3ank": load_i3ank_payload(db.session, history_limit=5)}
    except Exception as exc:
        logger.warning("I³ank treasury embed payload failed: %s", exc)
        return {}
