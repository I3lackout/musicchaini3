"""
Background economic VM audit worker (301s interval).
"""

from __future__ import annotations

import logging
import threading
import time
from typing import Any, Callable, Dict, Optional

from musicchain.adapters.epoch_finalization import replay_audit_chain
from musicchain.adapters.fork_detector import run_fork_detection_and_slash
from musicchain.adapters.validator_slashing import slash_from_audit_failure

logger = logging.getLogger(__name__)

DEFAULT_AUDIT_INTERVAL_SEC = 301


class BackgroundAuditWorker:
    """Periodically replay the audit chain and enter SAFE_MODE on failure."""

    def __init__(
        self,
        session_factory: Callable[[], Any],
        *,
        interval_sec: int = DEFAULT_AUDIT_INTERVAL_SEC,
        slash_on_failure: bool = True,
        flask_app: Any = None,
    ):
        self._session_factory = session_factory
        self._interval_sec = interval_sec
        self._slash_on_failure = slash_on_failure
        self._flask_app = flask_app
        self._stop = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._last_result: Optional[Dict[str, Any]] = None

    @property
    def last_result(self) -> Optional[Dict[str, Any]]:
        return self._last_result

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(
            target=self._run_loop,
            name="economic-vm-audit-worker",
            daemon=True,
        )
        self._thread.start()
        logger.info(
            "Background audit worker started (interval=%ss)",
            self._interval_sec,
        )

    def stop(self) -> None:
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=self._interval_sec + 5)
        logger.info("Background audit worker stopped")

    def run_once(self) -> Dict[str, Any]:
        if self._flask_app is not None:
            with self._flask_app.app_context():
                return self._run_once_inner()
        return self._run_once_inner()

    def _run_once_inner(self) -> Dict[str, Any]:
        from musicchain.adapters.economic_vm_startup import (
            _enter_safe_mode,
            _exit_safe_mode,
        )

        session = self._session_factory()
        try:
            fork_result = run_fork_detection_and_slash(
                session,
                auto_commit=True,
                enter_safe_mode=False,
            )
            if fork_result.get("forks_detected", 0) > 0:
                from musicchain.adapters.audit_cfcm_bridge import enrich_audit_with_cfcm

                fork_result = enrich_audit_with_cfcm(fork_result)
                _enter_safe_mode(fork_result)
                self._last_result = fork_result
                return fork_result

            result = replay_audit_chain(session)
            from musicchain.adapters.audit_cfcm_bridge import enrich_audit_with_cfcm

            result = enrich_audit_with_cfcm(result)
            self._last_result = result
            if result.get("success"):
                _exit_safe_mode()
            else:
                _enter_safe_mode(result)
                if self._slash_on_failure:
                    slash_from_audit_failure(session, result, auto_commit=True)
            return result
        finally:
            try:
                session.close()
            except Exception:
                pass

    def _run_loop(self) -> None:
        while not self._stop.is_set():
            try:
                self.run_once()
            except Exception as exc:
                logger.exception("Background audit worker iteration failed: %s", exc)
            self._stop.wait(self._interval_sec)


_worker: Optional[BackgroundAuditWorker] = None


def start_background_audit_worker(
    session_factory: Callable[[], Any],
    *,
    interval_sec: int = DEFAULT_AUDIT_INTERVAL_SEC,
    slash_on_failure: bool = True,
    flask_app: Any = None,
) -> BackgroundAuditWorker:
    global _worker
    if _worker is None:
        _worker = BackgroundAuditWorker(
            session_factory,
            interval_sec=interval_sec,
            slash_on_failure=slash_on_failure,
            flask_app=flask_app,
        )
    _worker.start()
    return _worker


def stop_background_audit_worker() -> None:
    global _worker
    if _worker is not None:
        _worker.stop()
        _worker = None
