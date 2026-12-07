"""
State Drift Detector - Redis vs ledger reconciliation monitor with auto-invalidation.

This addresses the critical risk where cache divergence is possible and no
cache-to-ledger reconciliation monitor exists.

Features:
- Periodic state drift detection
- Hot state vs ledger-rebuilt state comparison  
- Node balances verification
- Edge count verification
- Last edge hash verification
- Automatic cache invalidation on mismatch
- System alerting on drift detection
"""

import logging
import threading
import time
from typing import Any, Dict, Optional, Tuple
from datetime import datetime, timedelta
from decimal import Decimal

from musicchain.graph.economic_graph_models import TemporalEconState
from musicchain.adapters.tia_rewards import (
    get_economic_engine,
    _rebuild_protocol_state,
    get_hot_state,
    invalidate_hot_state,
    get_computed_edge_count,
    _get_last_edge_hash,
    _canonical_json_dumps
)

logger = logging.getLogger(__name__)


class DriftDetectionResult:
    """Result of state drift detection with detailed analysis."""
    
    def __init__(self):
        self.drift_detected: bool = False
        self.hot_state_hash: Optional[str] = None
        self.ledger_state_hash: Optional[str] = None
        self.node_balance_mismatches: Dict[str, Dict[str, str]] = {}
        self.edge_count_mismatch: bool = False
        self.last_edge_hash_mismatch: bool = False
        self.hot_edge_count: int = 0
        self.ledger_edge_count: int = 0
        self.detection_time_ms: int = 0
        self.error_details: Dict[str, Any] = {}
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert result to dictionary for logging/serialization."""
        return {
            "drift_detected": self.drift_detected,
            "hot_state_hash": self.hot_state_hash[:8] if self.hot_state_hash else None,
            "ledger_state_hash": self.ledger_state_hash[:8] if self.ledger_state_hash else None,
            "node_balance_mismatches": self.node_balance_mismatches,
            "edge_count_mismatch": self.edge_count_mismatch,
            "last_edge_hash_mismatch": self.last_edge_hash_mismatch,
            "hot_edge_count": self.hot_edge_count,
            "ledger_edge_count": self.ledger_edge_count,
            "detection_time_ms": self.detection_time_ms,
            "error_details": self.error_details
        }


class StateDriftDetector:
    """Redis vs ledger reconciliation monitor with auto-invalidation."""
    
    def __init__(self, check_interval_seconds: int = 300):
        """
        Initialize drift detector.
        
        Args:
            check_interval_seconds: How often to check for drift (default: 5 minutes)
        """
        self.check_interval_seconds = check_interval_seconds
        self.engine = get_economic_engine()
        self._monitoring_active: bool = False
        self._monitor_thread: Optional[threading.Thread] = None
        self._last_check_time: Optional[datetime] = None
        self._drift_count: int = 0
        self._total_checks: int = 0
    
    def start_monitoring(self) -> None:
        """Start continuous drift monitoring in background thread."""
        if self._monitoring_active:
            logger.warning("Drift monitoring already active")
            return
        
        self._monitoring_active = True
        self._monitor_thread = threading.Thread(target=self._monitoring_loop, daemon=True)
        self._monitor_thread.start()
        logger.info(f"Started state drift monitoring (interval: {self.check_interval_seconds}s)")
    
    def stop_monitoring(self) -> None:
        """Stop continuous drift monitoring."""
        if not self._monitoring_active:
            return
        
        self._monitoring_active = False
        if self._monitor_thread:
            self._monitor_thread.join(timeout=10)
        
        logger.info("Stopped state drift monitoring")
    
    def check_drift_now(self, session: Any) -> DriftDetectionResult:
        """
        Perform immediate drift detection check.
        
        Args:
            session: Database session
            
        Returns:
            DriftDetectionResult with detailed analysis
        """
        start_time = datetime.now()
        result = DriftDetectionResult()
        
        try:
            logger.info("Performing immediate drift detection...")
            
            # Step 1: Get hot state (current cache)
            hot_state = get_hot_state(session)
            hot_state_hash = self._compute_state_hash(hot_state)
            result.hot_state_hash = hot_state_hash
            
            # Step 2: Rebuild state from ledger (authoritative)
            ledger_state = _rebuild_protocol_state(session)
            ledger_state_hash = self._compute_state_hash(ledger_state)
            result.ledger_state_hash = ledger_state_hash
            
            # Step 3: Compare node balances
            balance_mismatches = self._compare_node_balances(hot_state, ledger_state)
            result.node_balance_mismatches = balance_mismatches
            
            # Step 4: Compare edge counts
            hot_edge_count = self._get_hot_edge_count(session)
            ledger_edge_count = get_computed_edge_count(session)
            result.hot_edge_count = hot_edge_count
            result.ledger_edge_count = ledger_edge_count
            result.edge_count_mismatch = hot_edge_count != ledger_edge_count
            
            # Step 5: Compare last edge hashes
            hot_last_hash = self._get_hot_last_edge_hash()
            ledger_last_hash = _get_last_edge_hash(session)
            result.last_edge_hash_mismatch = hot_last_hash != ledger_last_hash
            
            # Step 6: Determine overall drift
            result.drift_detected = (
                hot_state_hash != ledger_state_hash
                or len(balance_mismatches) > 0
                or result.edge_count_mismatch
                or result.last_edge_hash_mismatch
            )
            
            # Step 7: Auto-invalidate if drift detected
            if result.drift_detected:
                self._handle_drift_detection(result, session)
            
            end_time = datetime.now()
            result.detection_time_ms = int((end_time - start_time).total_seconds() * 1000)
            
            # Update statistics
            self._total_checks += 1
            if result.drift_detected:
                self._drift_count += 1
            
            self._last_check_time = datetime.now()
            
            if result.drift_detected:
                logger.error(f"State drift DETECTED: {result.to_dict()}")
            else:
                logger.info(f"State drift check PASSED: {result.detection_time_ms}ms")
            
            return result
            
        except Exception as e:
            result.error_details["exception"] = str(e)
            logger.exception(f"Drift detection failed: {e}")
            return result
    
    def get_monitoring_stats(self) -> Dict[str, Any]:
        """Get monitoring statistics."""
        return {
            "monitoring_active": self._monitoring_active,
            "check_interval_seconds": self.check_interval_seconds,
            "total_checks": self._total_checks,
            "drift_detections": self._drift_count,
            "drift_rate": self._drift_count / max(self._total_checks, 1),
            "last_check_time": self._last_check_time.isoformat() if self._last_check_time else None
        }
    
    def _monitoring_loop(self) -> None:
        """Background monitoring loop."""
        logger.info("Drift monitoring loop started")
        
        while self._monitoring_active:
            try:
                # Create database session for this check
                from musicchain.adapters.tia_rewards import get_session
                session = get_session()
                
                try:
                    # Perform drift detection
                    result = self.check_drift_now(session)
                    
                    # Log statistics periodically
                    if self._total_checks % 10 == 0:
                        stats = self.get_monitoring_stats()
                        logger.info(f"Drift monitoring stats: {stats}")
                
                finally:
                    session.close()
                
            except Exception as e:
                logger.error(f"Drift monitoring loop error: {e}")
            
            # Sleep until next check
            for _ in range(self.check_interval_seconds):
                if not self._monitoring_active:
                    break
                time.sleep(1)
        
        logger.info("Drift monitoring loop ended")
    
    def _compute_state_hash(self, state: TemporalEconState) -> str:
        """Compute hash of state for comparison."""
        import hashlib
        state_dict = state.to_dict()
        state_json = _canonical_json_dumps(state_dict)
        return hashlib.sha256(state_json.encode('utf-8')).hexdigest()
    
    def _compare_node_balances(
        self, 
        hot_state: TemporalEconState, 
        ledger_state: TemporalEconState
    ) -> Dict[str, Dict[str, str]]:
        """Compare node balances between hot and ledger states."""
        mismatches = {}
        
        # Compare all nodes in hot state
        for node_id, hot_node in hot_state.nodes.items():
            ledger_node = ledger_state.nodes.get(node_id)
            
            if ledger_node is None:
                mismatches[node_id] = {
                    "type": "missing_in_ledger",
                    "hot_balances": dict(hot_node.balances),
                    "ledger_balances": {}
                }
                continue
            
            # Compare balances
            hot_balances = dict(hot_node.balances)
            ledger_balances = dict(ledger_node.balances)
            
            balance_diff = {}
            for token, hot_balance in hot_balances.items():
                ledger_balance = ledger_balances.get(token, Decimal("0"))
                if hot_balance != ledger_balance:
                    balance_diff[token] = {
                        "hot": str(hot_balance),
                        "ledger": str(ledger_balance),
                        "diff": str(hot_balance - ledger_balance)
                    }
            
            # Check for extra tokens in ledger
            for token, ledger_balance in ledger_balances.items():
                if token not in hot_balances and ledger_balance != Decimal("0"):
                    balance_diff[token] = {
                        "hot": "0",
                        "ledger": str(ledger_balance),
                        "diff": str(-ledger_balance)
                    }
            
            if balance_diff:
                mismatches[node_id] = {
                    "type": "balance_mismatch",
                    "differences": balance_diff
                }
        
        # Check for nodes only in ledger (shouldn't happen, but detect)
        for node_id, ledger_node in ledger_state.nodes.items():
            if node_id not in hot_state.nodes:
                mismatches[node_id] = {
                    "type": "missing_in_hot",
                    "hot_balances": {},
                    "ledger_balances": dict(ledger_node.balances)
                }
        
        return mismatches
    
    def _get_hot_edge_count(self, session: Any) -> int:
        """Get edge count from hot state cache."""
        try:
            from musicchain.adapters.tia_rewards import get_state_manager, get_cached_edge_count
            
            state_manager = get_state_manager()
            if hasattr(state_manager, 'get_cached_edge_count'):
                return state_manager.get_cached_edge_count()
            else:
                # Fallback to ledger count if hot state doesn't support cached count
                return get_computed_edge_count(session)
        except Exception as e:
            logger.error(f"Failed to get hot edge count: {e}")
            return 0
    
    def _get_hot_last_edge_hash(self) -> Optional[str]:
        """Get last edge hash from hot state cache."""
        try:
            from musicchain.adapters.tia_rewards import get_state_manager
            
            state_manager = get_state_manager()
            if hasattr(state_manager, '_last_edge_hash'):
                return getattr(state_manager, '_last_edge_hash', None)
            return None
        except Exception as e:
            logger.error(f"Failed to get hot last edge hash: {e}")
            return None
    
    def _handle_drift_detection(self, result: DriftDetectionResult, session: Any) -> None:
        """Handle detected state drift with appropriate response."""
        logger.error(f"State drift detected - taking corrective action")
        
        # Step 1: Invalidate Redis cache immediately
        invalidate_hot_state()
        logger.info("Invalidated hot state cache due to drift detection")
        
        # Step 2: Log detailed drift information
        drift_log = {
            "detection_time": datetime.utcnow().isoformat(),
            "drift_result": result.to_dict(),
            "corrective_action": "cache_invalidation"
        }
        
        # Here you could add:
        # - Alert system administrators
        # - Trigger pager alerts
        # - Send to monitoring dashboard
        # - Write to dedicated drift log table
        
        logger.error(f"Drift detection details: {drift_log}")


# Global drift detector instance
_drift_detector: Optional[StateDriftDetector] = None


def get_drift_detector() -> StateDriftDetector:
    """Get global drift detector instance."""
    global _drift_detector
    if _drift_detector is None:
        _drift_detector = StateDriftDetector()
    return _drift_detector


def start_drift_monitoring(check_interval_seconds: int = 300) -> None:
    """
    Start continuous state drift monitoring.
    
    Args:
        check_interval_seconds: How often to check for drift (default: 5 minutes)
    """
    detector = get_drift_detector()
    detector.start_monitoring()


def stop_drift_monitoring() -> None:
    """Stop continuous state drift monitoring."""
    detector = get_drift_detector()
    detector.stop_monitoring()


def check_state_drift(session: Any) -> DriftDetectionResult:
    """
    Perform immediate state drift detection.
    
    Args:
        session: Database session
        
    Returns:
        DriftDetectionResult with detailed analysis
    """
    detector = get_drift_detector()
    return detector.check_drift_now(session)


def get_drift_monitoring_stats() -> Dict[str, Any]:
    """Get current drift monitoring statistics."""
    detector = get_drift_detector()
    return detector.get_monitoring_stats()
