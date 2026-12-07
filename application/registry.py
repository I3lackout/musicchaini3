"""
System component registry — lazy factories, no import-time side effects.
"""

from __future__ import annotations

import logging
from typing import Any, Callable, Dict, Optional, TypeVar

from application.runtime_context import RuntimeContext

logger = logging.getLogger(__name__)

T = TypeVar("T")


class SystemRegistry:
    """Deterministic wiring for consensus / economic subsystems."""

    def __init__(self, context: RuntimeContext):
        self.context = context
        self._factories: Dict[str, Callable[[], Any]] = {}
        self._singletons: Dict[str, Any] = {}
        self._register_defaults()

    def _register_defaults(self) -> None:
        self.register_factory("cfcm_matrix", self._build_cfcm_matrix)
        self.register_factory("audit_bridge", self._build_audit_bridge)
        self.register_factory("proof_service", self._build_proof_service)
        self.register_factory("simulation", self._build_simulation)
        self.register_factory("thermodynamic_engine", self._build_thermodynamic_engine)
        self.register_factory("economic_vm", self._build_economic_vm)

    def register_factory(self, name: str, factory: Callable[[], Any]) -> None:
        self._factories[name] = factory

    def get(self, name: str) -> Any:
        if name not in self._singletons:
            if name not in self._factories:
                raise KeyError(f"Unknown registry component: {name}")
            self._singletons[name] = self._factories[name]()
            logger.debug("Registry instantiated component: %s", name)
        return self._singletons[name]

    def peek(self, name: str) -> Optional[Any]:
        return self._singletons.get(name)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "registered": sorted(self._factories.keys()),
            "instantiated": sorted(self._singletons.keys()),
            "simulation_mode": self.context.simulation_mode,
        }

    @staticmethod
    def _build_cfcm_matrix() -> Dict[str, Any]:
        from musicchain.adapters.audit_cfcm_bridge import _cfcm_snapshot

        return _cfcm_snapshot()

    @staticmethod
    def _build_audit_bridge() -> Any:
        from musicchain.adapters import audit_cfcm_bridge

        return audit_cfcm_bridge

    @staticmethod
    def _build_proof_service() -> Any:
        from musicchain.adapters import proof_explorer_service

        return proof_explorer_service

    @staticmethod
    def _build_simulation() -> Any:
        from musicchain.adapters import simulation_mode

        return simulation_mode

    @staticmethod
    def _build_thermodynamic_engine() -> Any:
        from musicchain.core.thermodynamic_integration import ThermodynamicIntegrationLayer

        return ThermodynamicIntegrationLayer()

    @staticmethod
    def _build_economic_vm() -> Dict[str, Any]:
        from musicchain.adapters import economic_vm_startup

        return {
            "startup": economic_vm_startup,
            "ensure_audit": economic_vm_startup.ensure_startup_audit,
            "is_safe_mode": economic_vm_startup.is_economic_vm_safe_mode,
            "get_last_audit": economic_vm_startup.get_last_startup_audit,
        }
