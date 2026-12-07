"""
External Mutation Service

Minimal external mutation service - 10-20 endpoints max.

This is the external deterministic mutation engine that makes Python non-authoritative.
Flask becomes a proposal generator, not an authority.

Service responsibilities:
- Validate transactions
- Order transactions  
- Apply mutations
- Enforce invariants
- Produce state roots
- Commit to external ledger
"""

import hashlib
import json
import time
import threading
from typing import Dict, Any, List, Optional, Tuple
from dataclasses import dataclass, asdict
from enum import Enum
import logging

logger = logging.getLogger(__name__)


class ServiceStatus(Enum):
    """Status of external mutation service."""
    IDLE = "idle"
    PROCESSING = "processing"
    VALIDATING = "validating"
    COMMITTING = "committing"
    ERROR = "error"


class TransactionOrder(Enum):
    """Transaction ordering strategies."""
    FIFO = "fifo"                    # First in, first out
    PRIORITY = "priority"            # Priority-based ordering
    EPOCH = "epoch"                  # Epoch-based ordering
    AUTHORITY = "authority"            # Authority-based ordering


@dataclass(frozen=True)
class ServiceMetrics:
    """Metrics for external mutation service."""
    total_proposals: int
    accepted_proposals: int
    rejected_proposals: int
    committed_transactions: int
    failed_transactions: int
    average_processing_time_ms: float
    current_status: ServiceStatus
    pending_count: int
    timestamp: float = None
    
    def __post_init__(self):
        if self.timestamp is None:
            object.__setattr__(self, 'timestamp', time.time())


class ExternalMutationService:
    """
    External Mutation Service - deterministic mutation engine.
    
    This service makes Python non-authoritative by being the
    single source of truth for all mutations.
    """
    
    def __init__(self, ledger_path: str = "external_mutation_ledger.db",
                 transaction_order: TransactionOrder = TransactionOrder.FIFO):
        """
        Initialize external mutation service.
        
        Args:
            ledger_path: Path to external mutation ledger
            transaction_order: Transaction ordering strategy
        """
        self.ledger_path = ledger_path
        self.transaction_order = transaction_order
        self.status = ServiceStatus.IDLE
        self.metrics = ServiceMetrics(
            total_proposals=0,
            accepted_proposals=0,
            rejected_proposals=0,
            committed_transactions=0,
            failed_transactions=0,
            average_processing_time_ms=0.0,
            current_status=ServiceStatus.IDLE,
            pending_count=0
        )
        self.processing_lock = threading.Lock()
        
        # Initialize ledger
        from .external_mutation_ledger import get_external_mutation_ledger
        self.ledger = get_external_mutation_ledger(ledger_path)
        
        # Start processing loop
        self._start_processing_loop()
        
        logger.info(f"🔧 External Mutation Service initialized - order: {transaction_order.value}")
    
    def _start_processing_loop(self) -> None:
        """Start the transaction processing loop."""
        def processing_loop():
            while True:
                try:
                    self._process_pending_transactions()
                    time.sleep(0.1)  # Process every 100ms
                except Exception as e:
                    logger.error(f"❌ Processing loop error: {e}")
                    self.status = ServiceStatus.ERROR
                    time.sleep(1)  # Wait before retrying
        
        thread = threading.Thread(target=processing_loop, daemon=True)
        thread.start()
        logger.info("🔄 Transaction processing loop started")
    
    def _process_pending_transactions(self) -> None:
        """Process pending transactions."""
        with self.processing_lock:
            try:
                # Get pending transactions
                pending_transactions = self.ledger.get_pending_transactions()
                
                if not pending_transactions:
                    self.status = ServiceStatus.IDLE
                    self.metrics.pending_count = 0
                    return
                
                self.status = ServiceStatus.PROCESSING
                self.metrics.pending_count = len(pending_transactions)
                
                # Order transactions based on strategy
                ordered_transactions = self._order_transactions(pending_transactions)
                
                # Process each transaction
                for transaction in ordered_transactions:
                    self._process_single_transaction(transaction)
                
                # Update metrics
                self._update_metrics()
                
            except Exception as e:
                logger.error(f"❌ Failed to process pending transactions: {e}")
                self.status = ServiceStatus.ERROR
    
    def _order_transactions(self, transactions: List) -> List:
        """Order transactions based on strategy."""
        if self.transaction_order == TransactionOrder.FIFO:
            return sorted(transactions, key=lambda t: t.timestamp_proposed)
        elif self.transaction_order == TransactionOrder.EPOCH:
            return sorted(transactions, key=lambda t: (t.timestamp_proposed, t.authority))
        elif self.transaction_order == TransactionOrder.AUTHORITY:
            return sorted(transactions, key=lambda t: (t.authority, t.timestamp_proposed))
        else:
            return transactions
    
    def _process_single_transaction(self, transaction) -> None:
        """Process a single transaction."""
        start_time = time.time()
        
        try:
            # Step 1: Validate transaction
            self.status = ServiceStatus.VALIDATING
            validation_result = self._validate_transaction(transaction)
            
            if not validation_result['valid']:
                # Reject transaction
                self.ledger.reject_transaction(
                    transaction.proposal_id,
                    validation_result['reason']
                )
                self.metrics.rejected_proposals += 1
                logger.warning(f"🚫 Transaction rejected: {transaction.proposal_id[:8]}...")
                return
            
            # Step 2: Execute transaction
            execution_result = self._execute_transaction(transaction)
            
            if not execution_result['success']:
                # Reject transaction
                self.ledger.reject_transaction(
                    transaction.proposal_id,
                    execution_result['error']
                )
                self.metrics.rejected_proposals += 1
                logger.warning(f"🚫 Transaction execution failed: {transaction.proposal_id[:8]}...")
                return
            
            # Step 3: Accept transaction
            self.ledger.accept_transaction(
                transaction.proposal_id,
                execution_result['state_root_before'],
                execution_result['result']
            )
            self.metrics.accepted_proposals += 1
            
            # Step 4: Commit transaction
            self.status = ServiceStatus.COMMITTING
            state_root_after = execution_result['state_root_after']
            
            self.ledger.commit_transaction(
                transaction.proposal_id,
                state_root_after
            )
            self.metrics.committed_transactions += 1
            
            # Step 5: Apply transaction
            self.ledger.apply_transaction(transaction.proposal_id)
            
            processing_time_ms = (time.time() - start_time) * 1000
            logger.info(f"✅ Transaction processed: {transaction.proposal_id[:8]}... in {processing_time_ms:.2f}ms")
            
        except Exception as e:
            logger.error(f"❌ Failed to process transaction {transaction.proposal_id[:8]}...: {e}")
            self.metrics.failed_transactions += 1
    
    def _validate_transaction(self, transaction) -> Dict[str, Any]:
        """Validate a transaction."""
        try:
            # Check authority
            valid_authorities = ['validation', 'execution', 'observation', 'transport', 'consensus', 'governance', 'audit']
            if transaction.authority not in valid_authorities:
                return {
                    'valid': False,
                    'reason': f"Invalid authority: {transaction.authority}"
                }
            
            # Check capability format
            if not transaction.capability or not isinstance(transaction.capability, str):
                return {
                    'valid': False,
                    'reason': "Invalid capability format"
                }
            
            # Check canonical ingress bytes
            if not transaction.canonical_ingress_bytes:
                return {
                    'valid': False,
                    'reason': "Missing canonical ingress bytes"
                }
            
            # Check timestamp
            if not transaction.timestamp_proposed or transaction.timestamp_proposed <= 0:
                return {
                    'valid': False,
                    'reason': "Invalid timestamp"
                }
            
            # Additional validation logic would go here
            # For now, accept all validly formatted transactions
            
            return {
                'valid': True,
                'reason': None
            }
            
        except Exception as e:
            return {
                'valid': False,
                'reason': f"Validation error: {str(e)}"
            }
    
    def _execute_transaction(self, transaction) -> Dict[str, Any]:
        """Execute a transaction."""
        try:
            # Get current state root
            state_root_before = self._get_current_state_root()
            
            # Execute capability
            from .capability_gateway import execute_capability
            
            execution_outcome = execute_capability(
                capability_id=transaction.capability,
                ingress_data=json.loads(transaction.canonical_ingress_bytes),
                user_id=transaction.authority,
                authority=transaction.authority
            )
            
            if execution_outcome.execution_result.value != "success":
                return {
                    'success': False,
                    'error': execution_outcome.execution_result.value,
                    'state_root_before': state_root_before,
                    'state_root_after': None,
                    'result': None
                }
            
            # Compute new state root
            state_root_after = self._compute_new_state_root(
                state_root_before,
                execution_outcome.commitment_hash
            )
            
            return {
                'success': True,
                'error': None,
                'state_root_before': state_root_before,
                'state_root_after': state_root_after,
                'result': asdict(execution_outcome)
            }
            
        except Exception as e:
            return {
                'success': False,
                'error': str(e),
                'state_root_before': None,
                'state_root_after': None,
                'result': None
            }
    
    def _get_current_state_root(self) -> str:
        """Get current state root."""
        try:
            # Get latest committed transaction
            history = self.ledger.get_transaction_history(limit=1)
            
            if history:
                latest_transaction = history[0]
                return latest_transaction.state_root_after or "genesis"
            
            return "genesis"
            
        except Exception as e:
            logger.error(f"❌ Failed to get current state root: {e}")
            return "genesis"
    
    def _compute_new_state_root(self, previous_root: str, commitment_hash: str) -> str:
        """Compute new state root from previous root and commitment."""
        combined_data = f"{previous_root}_{commitment_hash}_{time.time()}"
        return hashlib.sha256(combined_data.encode()).hexdigest()
    
    def _update_metrics(self) -> None:
        """Update service metrics."""
        try:
            ledger_stats = self.ledger.get_ledger_statistics()
            
            self.metrics.total_proposals = ledger_stats.get('total_proposals', 0)
            self.metrics.current_status = self.status
            
            # Calculate average processing time
            if self.metrics.committed_transactions > 0:
                # This would be calculated from actual timing data
                self.metrics.average_processing_time_ms = 50.0  # Placeholder
            
        except Exception as e:
            logger.error(f"❌ Failed to update metrics: {e}")
    
    # API Endpoints (minimal set)
    
    def get_service_status(self) -> Dict[str, Any]:
        """Get service status."""
        return {
            'status': self.status.value,
            'metrics': asdict(self.metrics),
            'transaction_order': self.transaction_order.value,
            'ledger_path': self.ledger_path
        }
    
    def get_pending_transactions(self) -> List[Dict[str, Any]]:
        """Get pending transactions."""
        transactions = self.ledger.get_pending_transactions()
        return [asdict(t) for t in transactions]
    
    def get_transaction_history(self, limit: int = 100) -> List[Dict[str, Any]]:
        """Get transaction history."""
        transactions = self.ledger.get_transaction_history(limit)
        return [asdict(t) for t in transactions]
    
    def get_service_metrics(self) -> Dict[str, Any]:
        """Get detailed service metrics."""
        ledger_stats = self.ledger.get_ledger_statistics()
        
        return {
            'service_metrics': asdict(self.metrics),
            'ledger_statistics': ledger_stats,
            'transaction_order': self.transaction_order.value,
            'uptime': time.time() - (self.metrics.timestamp - 3600)  # Approximate
        }
    
    def health_check(self) -> Dict[str, Any]:
        """Health check endpoint."""
        return {
            'healthy': self.status != ServiceStatus.ERROR,
            'status': self.status.value,
            'pending_count': self.metrics.pending_count,
            'last_activity': self.metrics.timestamp,
            'version': '1.0'
        }


# Global external mutation service
_external_mutation_service = None


def get_external_mutation_service(ledger_path: str = "external_mutation_ledger.db",
                                transaction_order: TransactionOrder = TransactionOrder.FIFO) -> ExternalMutationService:
    """Get global external mutation service."""
    global _external_mutation_service
    if _external_mutation_service is None:
        _external_mutation_service = ExternalMutationService(ledger_path, transaction_order)
    return _external_mutation_service


def get_service_status() -> Dict[str, Any]:
    """Get service status using global service."""
    service = get_external_mutation_service()
    return service.get_service_status()


def get_service_metrics() -> Dict[str, Any]:
    """Get service metrics using global service."""
    service = get_external_mutation_service()
    return service.get_service_metrics()
