"""
Deterministic kernel attachment — layers Economic VM / CFCM / thermodynamics
on top of ``app_clean`` (the canonical split application).
"""

from __future__ import annotations

import logging
import os
import sys
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

from dotenv import load_dotenv

from datetime_utils import configure_process_timezone
from application.legacy_bridge import patch_thermodynamic_globals, set_active_registry
from application.registry import SystemRegistry
from application.runtime_context import RuntimeContext

logger = logging.getLogger(__name__)

socketio: Any = None


def setup_python_path() -> None:
    root = Path(__file__).resolve().parent.parent
    for p in (str(root), str(root / "routes" / "helpers")):
        if p not in sys.path:
            sys.path.insert(0, p)


def bootstrap_kernel(
    app: Any,
    *,
    config: Optional[Dict[str, Any]] = None,
    autostart_runtime: Optional[bool] = None,
) -> Tuple[RuntimeContext, SystemRegistry]:
    """
    Attach registry + runtime context to an existing Flask app (typically ``app_clean.app``).
    """
    load_dotenv()
    tz_name = configure_process_timezone()
    app.config.setdefault("TIMEZONE", tz_name)
    context = RuntimeContext.from_environment()
    if config:
        context = RuntimeContext(
            safe_mode=context.safe_mode,
            simulation_mode=config.get("simulation_mode", context.simulation_mode),
            strict_consensus=context.strict_consensus,
            autostart_runtime=config.get("autostart_runtime", context.autostart_runtime),
            autostart_scheduler=config.get("autostart_scheduler", context.autostart_scheduler),
            autostart_background_audit=config.get(
                "autostart_background_audit", context.autostart_background_audit
            ),
            autostart_redis_worker=config.get(
                "autostart_redis_worker", context.autostart_redis_worker
            ),
            include_legacy_monolith=context.include_legacy_monolith,
            database_url=config.get("SQLALCHEMY_DATABASE_URI", context.database_url),
            secret_key=config.get("SECRET_KEY", context.secret_key),
            audit_interval_sec=context.audit_interval_sec,
            extra=context.extra,
        )

    if autostart_runtime is not None:
        context = RuntimeContext(
            safe_mode=context.safe_mode,
            simulation_mode=context.simulation_mode,
            strict_consensus=context.strict_consensus,
            autostart_runtime=autostart_runtime,
            autostart_scheduler=context.autostart_scheduler,
            autostart_background_audit=context.autostart_background_audit,
            autostart_redis_worker=context.autostart_redis_worker,
            include_legacy_monolith=context.include_legacy_monolith,
            database_url=context.database_url,
            secret_key=context.secret_key,
            audit_interval_sec=context.audit_interval_sec,
            extra=context.extra,
        )

    registry = SystemRegistry(context)
    app.extensions["mc_runtime"] = context
    app.extensions["mc_registry"] = registry
    set_active_registry(registry)
    patch_thermodynamic_globals()

    if context.simulation_mode:
        from musicchain.adapters.economic_vm_startup import set_simulation_bypass

        set_simulation_bypass(True)

    @app.context_processor
    def inject_runtime_flags():
        try:
            from musicchain.adapters.economic_vm_startup import is_economic_vm_safe_mode

            safe_mode = is_economic_vm_safe_mode()
        except Exception as exc:
            logger.warning("Economic VM safe-mode probe unavailable: %s", exc)
            safe_mode = False
        return {
            "economic_vm_safe_mode": safe_mode,
            "simulation_mode": context.simulation_mode,
        }

    if context.autostart_runtime:
        init_runtime_services(app, context, registry)

    app.logger.info(
        "Economic VM kernel attached (simulation=%s audit_autostart=%s)",
        context.simulation_mode,
        context.autostart_background_audit,
    )
    return context, registry


def init_runtime_services(app: Any, context: RuntimeContext, registry: SystemRegistry) -> None:
    """Explicit runtime init for audit worker + thermodynamic engine (not import-time)."""
    with app.app_context():
        economic_vm = registry.get("economic_vm")

        if context.autostart_background_audit and not context.simulation_mode:
            try:
                from blockchain_models import db

                economic_vm["startup"].start_economic_vm_background_audit(
                    lambda: db.session,
                    interval_sec=context.audit_interval_sec,
                    flask_app=app,
                )
                app.logger.info(
                    "Background economic VM audit started (interval=%ss)",
                    context.audit_interval_sec,
                )
            except Exception as exc:
                app.logger.warning("Background audit worker not started: %s", exc)

        try:
            registry.get("thermodynamic_engine")
            app.logger.info("Thermodynamic integration layer ready")
        except Exception as exc:
            app.logger.warning("Thermodynamic engine init deferred: %s", exc)


def create_app(config: Optional[Dict[str, Any]] = None) -> Any:
    """
    Application factory — delegates to ``app_clean`` then attaches the economic kernel.

    ``app_clean`` is the canonical outsourced split system (routes, blueprints,
    scheduler, Socket.IO). This layer only adds deterministic VM/CFCM/thermo wiring.
    """
    global socketio
    setup_python_path()
    load_dotenv()

    import app_clean

    app = app_clean.create_app(config)
    socketio = getattr(app_clean, "socketio", None)
    app.extensions.setdefault("socketio", socketio)

    autostart = None
    if config and "autostart_runtime" in config:
        autostart = config["autostart_runtime"]
    elif os.environ.get("MUSICCHAIN_AUTOSTART_RUNTIME", "1") == "0":
        autostart = False

    bootstrap_kernel(app, config=config, autostart_runtime=autostart)
    return app


def create_legacy_app() -> Tuple[Any, Any]:
    """Full historical monolith — escape hatch only."""
    import app_monolith

    return app_monolith.app, getattr(app_monolith, "socketio", None)
