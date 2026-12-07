"""
Economic VM startup gate: cold-start audit replay and SAFE_MODE.

Before serving state, verify sealed epochs (system root, chain root, proofs,
signatures, quorum). On failure the node enters SAFE_MODE and refuses to
apply or serve economic transitions.
"""

from __future__ import annotations

import logging
from typing import Any, Dict, Optional

from musicchain.adapters.epoch_finalization import replay_audit_chain

logger = logging.getLogger(__name__)

_safe_mode: bool = False
_audit_completed: bool = False
_last_audit_result: Optional[Dict[str, Any]] = None
_simulation_bypass: bool = False


def set_simulation_bypass(enabled: bool = True) -> None:
    """Disable startup audit / SAFE_MODE gates during cluster simulation."""
    from musicchain.adapters.simulation_mode import (
        reset_simulation_bypass,
        set_simulation_bypass as _set,
    )

    _set(enabled)
    global _safe_mode, _audit_completed, _simulation_bypass
    _simulation_bypass = enabled
    if enabled:
        _safe_mode = False
        _audit_completed = False


def is_simulation_bypass() -> bool:
    from musicchain.adapters.simulation_mode import is_simulation_bypass as _is

    return _is()


def _enter_safe_mode(result: Dict[str, Any]) -> None:
    global _safe_mode, _last_audit_result
    _safe_mode = True
    _last_audit_result = result


def _exit_safe_mode() -> None:
    global _safe_mode
    _safe_mode = False


def is_economic_vm_safe_mode() -> bool:
    return _safe_mode


def get_last_startup_audit() -> Optional[Dict[str, Any]]:
    return _last_audit_result


def ensure_startup_audit(session: Any, *, force: bool = False) -> Dict[str, Any]:
    """
    Run cold-start audit once per process. Sets SAFE_MODE on any failure.
    """
    global _safe_mode, _audit_completed, _last_audit_result
    from musicchain.adapters.simulation_mode import is_simulation_bypass

    if is_simulation_bypass():
        return {"success": True, "simulation_bypass": True}

    if _audit_completed and not force:
        return _last_audit_result or {"success": not _safe_mode, "cached": True}

    from musicchain.adapters.fork_detector import run_fork_detection_and_slash

    fork_result = run_fork_detection_and_slash(
        session, auto_commit=True, enter_safe_mode=True
    )
    if fork_result.get("forks_detected", 0) > 0:
        from musicchain.adapters.audit_cfcm_bridge import enrich_audit_with_cfcm

        fork_result = enrich_audit_with_cfcm(fork_result)
        _last_audit_result = fork_result
        _audit_completed = True
        return fork_result

    result = replay_audit_chain(session)
    from musicchain.adapters.audit_cfcm_bridge import enrich_audit_with_cfcm

    result = enrich_audit_with_cfcm(result)
    _last_audit_result = result
    _audit_completed = True

    from musicchain.adapters.safe_mode_spec import derive_safe_mode_from_audit_failure

    safe_verdict = derive_safe_mode_from_audit_failure(result)
    if safe_verdict.required:
        _enter_safe_mode({**result, "safe_mode_verdict": safe_verdict.to_dict()})
        logger.critical(
            "Economic VM startup audit FAILED (%s epochs) — entering SAFE_MODE",
            result.get("epochs_audited", 0),
        )
    else:
        _exit_safe_mode()
        logger.info(
            "Economic VM startup audit passed (%s epochs audited)",
            result.get("epochs_audited", 0),
        )
    return result


def require_economic_vm_operational() -> None:
    """Raise if the node is in SAFE_MODE after a failed startup audit."""
    from musicchain.adapters.simulation_mode import is_simulation_bypass

    if is_simulation_bypass():
        return
    if _safe_mode:
        raise RuntimeError(
            "Economic VM is in SAFE_MODE: startup audit chain verification failed. "
            "Refusing to serve or mutate economic state."
        )


def reset_startup_audit_state() -> None:
    """Test helper: clear cached audit / SAFE_MODE flags (preserves simulation bypass)."""
    global _safe_mode, _audit_completed, _last_audit_result

    _safe_mode = False
    _audit_completed = False
    _last_audit_result = None


def start_economic_vm_background_audit(
    session_factory: Any,
    *,
    interval_sec: int = 301,
    flask_app: Any = None,
) -> None:
    """Start periodic audit replay (default every 301 seconds)."""
    from musicchain.adapters.background_audit_worker import start_background_audit_worker

    start_background_audit_worker(
        session_factory,
        interval_sec=interval_sec,
        flask_app=flask_app,
    )
