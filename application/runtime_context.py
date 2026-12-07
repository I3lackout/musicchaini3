"""
Immutable runtime snapshot — single source of truth for consensus-affecting flags.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Any, Dict, Optional


@dataclass(frozen=True)
class RuntimeContext:
    """Process-wide runtime configuration (immutable after bootstrap)."""

    safe_mode: bool = False
    simulation_mode: bool = False
    strict_consensus: bool = False
    autostart_runtime: bool = True
    autostart_scheduler: bool = False
    autostart_background_audit: bool = True
    autostart_redis_worker: bool = False
    include_legacy_monolith: bool = False
    database_url: str = "sqlite:///musicchain.db"
    secret_key: str = "dev-key-change-in-production"
    audit_interval_sec: int = 301
    extra: Dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_environment(cls, overrides: Optional[Dict[str, Any]] = None) -> "RuntimeContext":
        overrides = overrides or {}

        def _flag(name: str, default: str = "0") -> bool:
            return os.environ.get(name, default) not in ("0", "false", "False", "")

        return cls(
            safe_mode=False,
            simulation_mode=_flag("MUSICCHAIN_SIMULATION_MODE"),
            strict_consensus=_flag("MUSICCHAIN_STRICT_CONSENSUS"),
            autostart_runtime=_flag("MUSICCHAIN_AUTOSTART_RUNTIME", "1"),
            autostart_scheduler=_flag("MUSICCHAIN_SCHEDULER_AUTOSTART"),
            autostart_background_audit=_flag("MUSICCHAIN_AUDIT_AUTOSTART", "1"),
            autostart_redis_worker=_flag("MUSICCHAIN_REDIS_AUTOSTART"),
            include_legacy_monolith=_flag("MUSICCHAIN_LEGACY_MONOLITH"),
            database_url=os.environ.get(
                "DATABASE_URL", overrides.get("database_url", "sqlite:///musicchain.db")
            ),
            secret_key=os.environ.get(
                "SECRET_KEY", overrides.get("secret_key", "dev-key-change-in-production")
            ),
            audit_interval_sec=int(os.environ.get("MUSICCHAIN_AUDIT_INTERVAL", "301")),
            extra=dict(overrides.get("extra") or {}),
        )

    def with_safe_mode(self, active: bool) -> "RuntimeContext":
        return RuntimeContext(
            safe_mode=active,
            simulation_mode=self.simulation_mode,
            strict_consensus=self.strict_consensus,
            autostart_runtime=self.autostart_runtime,
            autostart_scheduler=self.autostart_scheduler,
            autostart_background_audit=self.autostart_background_audit,
            autostart_redis_worker=self.autostart_redis_worker,
            include_legacy_monolith=self.include_legacy_monolith,
            database_url=self.database_url,
            secret_key=self.secret_key,
            audit_interval_sec=self.audit_interval_sec,
            extra=self.extra,
        )
