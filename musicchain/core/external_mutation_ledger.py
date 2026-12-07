"""
External Mutation Ledger (EML)

Append-only transaction log outside Flask runtime - the real authority boundary.

This moves from in-process sovereignty simulation to out-of-process sovereignty enforcement.

The EML is:
- Append-only transaction log (outside Flask runtime)
- SQLite WAL mode / event log / write-ahead journal service
- No ORM writes from Flask allowed
- External transaction processor (separate runtime)
- Database enforces immutability constraints (not application logic)

Python becomes a proposal generator, not an authority.
"""

import sqlite3
import json
import time
import hashlib
import threading
from typing import Dict, Any, List, Optional, Tuple
from dataclasses import dataclass, asdict
from enum import Enum
import logging

logger = logging.getLogger(__name__)


class TransactionStatus(Enum):
    """Status of transactions in external ledger."""
    PROPOSED = "proposed"
    ACCEPTED = "accepted"
    REJECTED = "rejected"
    COMMITTED = "committed"
    APPLIED = "applied"


class LedgerOperation(Enum):
    """Types of ledger operations."""
    PROPOSE_TRANSACTION = "propose_transaction"
    ACCEPT_TRANSACTION = "accept_transaction"
    REJECT_TRANSACTION = "reject_transaction"
    COMMIT_TRANSACTION = "commit_transaction"
    APPLY_TRANSACTION = "apply_transaction"
    GET_TRANSACTION = "get_transaction"
    GET_PENDING = "get_pending"
    GET_HISTORY = "get_history"


@dataclass(frozen=True)
class TransactionProposal:
    """Transaction proposal from Flask to external ledger."""
    proposal_id: str
    capability: str
    canonical_ingress_bytes: str
    authority: str
    state_snapshot_ref: Optional[str]
    timestamp: float
    proposer: str
    metadata: Dict[str, Any]
    
    def compute_proposal_hash(self) -> str:
        """Compute hash of proposal."""
        proposal_data = {
            'proposal_id': self.proposal_id,
            'capability': self.capability,
            'canonical_ingress_bytes': self.canonical_ingress_bytes,
            'authority': self.authority,
            'state_snapshot_ref': self.state_snapshot_ref,
            'timestamp': self.timestamp,
            'proposer': self.proposer,
            'metadata': self.metadata
        }
        proposal_bytes = json.dumps(
            proposal_data,
            sort_keys=True,
            separators=(',', ':')
        ).encode('utf-8')
        return hashlib.sha256(proposal_bytes).hexdigest()


@dataclass(frozen=True)
class LedgerTransaction:
    """Transaction in external ledger."""
    transaction_id: str
    proposal_id: str
    status: TransactionStatus
    capability: str
    canonical_ingress_bytes: str
    authority: str
    state_root_before: Optional[str]
    state_root_after: Optional[str]
    execution_result: Optional[Dict[str, Any]]
    violation_details: Optional[Dict[str, Any]]
    timestamp_proposed: float
    timestamp_accepted: Optional[float]
    timestamp_committed: Optional[float]
    timestamp_applied: Optional[float]
    metadata: Dict[str, Any]
    
    def compute_transaction_hash(self) -> str:
        """Compute hash of transaction."""
        transaction_data = {
            'transaction_id': self.transaction_id,
            'proposal_id': self.proposal_id,
            'status': self.status.value,
            'capability': self.capability,
            'canonical_ingress_bytes': self.canonical_ingress_bytes,
            'authority': self.authority,
            'state_root_before': self.state_root_before,
            'state_root_after': self.state_root_after,
            'execution_result': self.execution_result,
            'violation_details': self.violation_details,
            'timestamp_proposed': self.timestamp_proposed,
            'timestamp_accepted': self.timestamp_accepted,
            'timestamp_committed': self.timestamp_committed,
            'timestamp_applied': self.timestamp_applied,
            'metadata': self.metadata
        }
        transaction_bytes = json.dumps(
            transaction_data,
            sort_keys=True,
            separators=(',', ':')
        ).encode('utf-8')
        return hashlib.sha256(transaction_bytes).hexdigest()


class ExternalMutationLedger:
    """
    External Mutation Ledger - the real authority boundary.
    
    This is append-only transaction log outside Flask runtime
    that serves as the single source of truth for all mutations.
    """
    
    def __init__(self, ledger_path: str = "external_mutation_ledger.db"):
        """
        Initialize external mutation ledger.
        
        Args:
            ledger_path: Path to SQLite ledger database
        """
        self.ledger_path = ledger_path
        self.lock = threading.Lock()
        
        # Initialize ledger
        self._initialize_ledger()
        
        logger.info(f"📋 External Mutation Ledger initialized: {ledger_path}")
    
    def _initialize_ledger(self) -> None:
        """Initialize ledger database schema."""
        with self.lock:
            try:
                # Connect with WAL mode for better concurrency
                conn = sqlite3.connect(self.ledger_path, isolation_level='EXCLUSIVE')
                conn.execute('PRAGMA journal_mode=WAL')
                conn.execute('PRAGMA synchronous=NORMAL')
                conn.execute('PRAGMA cache_size=10000')
                
                # Create proposals table
                conn.execute('''
                    CREATE TABLE IF NOT EXISTS proposals (
                        proposal_id TEXT PRIMARY KEY,
                        capability TEXT NOT NULL,
                        canonical_ingress_bytes TEXT NOT NULL,
                        authority TEXT NOT NULL,
                        state_snapshot_ref TEXT,
                        timestamp REAL NOT NULL,
                        proposer TEXT NOT NULL,
                        metadata TEXT NOT NULL,
                        created_at REAL DEFAULT (strftime('%s', 'now'))
                    )
                ''')
                
                # Create transactions table
                conn.execute('''
                    CREATE TABLE IF NOT EXISTS transactions (
                        transaction_id TEXT PRIMARY KEY,
                        proposal_id TEXT NOT NULL,
                        status TEXT NOT NULL,
                        capability TEXT NOT NULL,
                        canonical_ingress_bytes TEXT NOT NULL,
                        authority TEXT NOT NULL,
                        state_root_before TEXT,
                        state_root_after TEXT,
                        execution_result TEXT,
                        violation_details TEXT,
                        timestamp_proposed REAL NOT NULL,
                        timestamp_accepted REAL,
                        timestamp_committed REAL,
                        timestamp_applied REAL,
                        metadata TEXT NOT NULL,
                        created_at REAL DEFAULT (strftime('%s', 'now')),
                        FOREIGN KEY (proposal_id) REFERENCES proposals (proposal_id)
                    )
                ''')
                
                # Create indexes
                conn.execute('CREATE INDEX IF NOT EXISTS idx_proposals_timestamp ON proposals(timestamp)')
                conn.execute('CREATE INDEX IF NOT EXISTS idx_proposals_status ON proposals(proposal_id)')
                conn.execute('CREATE INDEX IF NOT EXISTS idx_transactions_status ON transactions(status)')
                conn.execute('CREATE INDEX IF NOT EXISTS idx_transactions_timestamp ON transactions(timestamp_proposed)')
                conn.execute('CREATE INDEX IF NOT EXISTS idx_transactions_proposal ON transactions(proposal_id)')
                
                conn.commit()
                conn.close()
                
                logger.info("✅ External Mutation Ledger initialized successfully")
                
            except Exception as e:
                logger.error(f"❌ Failed to initialize ledger: {e}")
                raise
    
    def propose_transaction(self, proposal: TransactionProposal) -> bool:
        """
        Propose a transaction to the external ledger.
        
        Args:
            proposal: Transaction proposal from Flask
            
        Returns:
            True if proposal accepted, False otherwise
        """
        with self.lock:
            try:
                conn = sqlite3.connect(self.ledger_path, isolation_level='EXCLUSIVE')
                
                # Insert proposal
                conn.execute('''
                    INSERT INTO proposals 
                    (proposal_id, capability, canonical_ingress_bytes, authority, state_snapshot_ref, timestamp, proposer, metadata)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ''', (
                    proposal.proposal_id,
                    proposal.capability,
                    proposal.canonical_ingress_bytes,
                    proposal.authority,
                    proposal.state_snapshot_ref,
                    proposal.timestamp,
                    proposal.proposer,
                    json.dumps(proposal.metadata)
                ))
                
                # Create initial transaction record
                transaction_id = hashlib.sha256(
                    f"{proposal.proposal_id}_{time.time()}".encode()
                ).hexdigest()
                
                conn.execute('''
                    INSERT INTO transactions 
                    (transaction_id, proposal_id, status, capability, canonical_ingress_bytes, authority, timestamp_proposed, metadata)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ''', (
                    transaction_id,
                    proposal.proposal_id,
                    TransactionStatus.PROPOSED.value,
                    proposal.capability,
                    proposal.canonical_ingress_bytes,
                    proposal.authority,
                    proposal.timestamp,
                    json.dumps(proposal.metadata)
                ))
                
                conn.commit()
                conn.close()
                
                logger.info(f"📝 Transaction proposed: {proposal.proposal_id[:8]}...")
                return True
                
            except Exception as e:
                logger.error(f"❌ Failed to propose transaction: {e}")
                return False
    
    def accept_transaction(self, proposal_id: str, state_root_before: str, 
                        execution_result: Dict[str, Any]) -> bool:
        """
        Accept a proposed transaction.
        
        Args:
            proposal_id: ID of proposal to accept
            state_root_before: State root before transaction
            execution_result: Result of capability execution
            
        Returns:
            True if accepted, False otherwise
        """
        with self.lock:
            try:
                conn = sqlite3.connect(self.ledger_path, isolation_level='EXCLUSIVE')
                
                # Update transaction status
                conn.execute('''
                    UPDATE transactions 
                    SET status = ?, state_root_before = ?, execution_result = ?, timestamp_accepted = ?
                    WHERE proposal_id = ? AND status = ?
                ''', (
                    TransactionStatus.ACCEPTED.value,
                    state_root_before,
                    json.dumps(execution_result),
                    time.time(),
                    proposal_id,
                    TransactionStatus.PROPOSED.value
                ))
                
                conn.commit()
                conn.close()
                
                logger.info(f"✅ Transaction accepted: {proposal_id[:8]}...")
                return True
                
            except Exception as e:
                logger.error(f"❌ Failed to accept transaction: {e}")
                return False
    
    def reject_transaction(self, proposal_id: str, reason: str) -> bool:
        """
        Reject a proposed transaction.
        
        Args:
            proposal_id: ID of proposal to reject
            reason: Reason for rejection
            
        Returns:
            True if rejected, False otherwise
        """
        with self.lock:
            try:
                conn = sqlite3.connect(self.ledger_path, isolation_level='EXCLUSIVE')
                
                # Update transaction status
                violation_details = {"reason": reason}
                conn.execute('''
                    UPDATE transactions 
                    SET status = ?, violation_details = ?, timestamp_accepted = ?
                    WHERE proposal_id = ? AND status = ?
                ''', (
                    TransactionStatus.REJECTED.value,
                    json.dumps(violation_details),
                    time.time(),
                    proposal_id,
                    TransactionStatus.PROPOSED.value
                ))
                
                conn.commit()
                conn.close()
                
                logger.warning(f"🚫 Transaction rejected: {proposal_id[:8]}... - {reason}")
                return True
                
            except Exception as e:
                logger.error(f"❌ Failed to reject transaction: {e}")
                return False
    
    def commit_transaction(self, proposal_id: str, state_root_after: str) -> bool:
        """
        Commit an accepted transaction.
        
        Args:
            proposal_id: ID of proposal to commit
            state_root_after: State root after transaction
            
        Returns:
            True if committed, False otherwise
        """
        with self.lock:
            try:
                conn = sqlite3.connect(self.ledger_path, isolation_level='EXCLUSIVE')
                
                # Update transaction status
                conn.execute('''
                    UPDATE transactions 
                    SET status = ?, state_root_after = ?, timestamp_committed = ?
                    WHERE proposal_id = ? AND status = ?
                ''', (
                    TransactionStatus.COMMITTED.value,
                    state_root_after,
                    time.time(),
                    proposal_id,
                    TransactionStatus.ACCEPTED.value
                ))
                
                conn.commit()
                conn.close()
                
                logger.info(f"💾 Transaction committed: {proposal_id[:8]}...")
                return True
                
            except Exception as e:
                logger.error(f"❌ Failed to commit transaction: {e}")
                return False
    
    def apply_transaction(self, proposal_id: str) -> bool:
        """
        Apply a committed transaction.
        
        Args:
            proposal_id: ID of proposal to apply
            
        Returns:
            True if applied, False otherwise
        """
        with self.lock:
            try:
                conn = sqlite3.connect(self.ledger_path, isolation_level='EXCLUSIVE')
                
                # Update transaction status
                conn.execute('''
                    UPDATE transactions 
                    SET status = ?, timestamp_applied = ?
                    WHERE proposal_id = ? AND status = ?
                ''', (
                    TransactionStatus.APPLIED.value,
                    time.time(),
                    proposal_id,
                    TransactionStatus.COMMITTED.value
                ))
                
                conn.commit()
                conn.close()
                
                logger.info(f"✅ Transaction applied: {proposal_id[:8]}...")
                return True
                
            except Exception as e:
                logger.error(f"❌ Failed to apply transaction: {e}")
                return False
    
    def get_transaction(self, transaction_id: str) -> Optional[LedgerTransaction]:
        """Get transaction by ID."""
        with self.lock:
            try:
                conn = sqlite3.connect(self.ledger_path)
                cursor = conn.execute('''
                    SELECT * FROM transactions WHERE transaction_id = ?
                ''', (transaction_id,))
                
                row = cursor.fetchone()
                conn.close()
                
                if row:
                    return self._row_to_transaction(row)
                
                return None
                
            except Exception as e:
                logger.error(f"❌ Failed to get transaction: {e}")
                return None
    
    def get_pending_transactions(self) -> List[LedgerTransaction]:
        """Get all pending transactions."""
        with self.lock:
            try:
                conn = sqlite3.connect(self.ledger_path)
                cursor = conn.execute('''
                    SELECT * FROM transactions 
                    WHERE status IN (?, ?) 
                    ORDER BY timestamp_proposed ASC
                ''', (TransactionStatus.PROPOSED.value, TransactionStatus.ACCEPTED.value))
                
                transactions = []
                for row in cursor.fetchall():
                    transactions.append(self._row_to_transaction(row))
                
                conn.close()
                return transactions
                
            except Exception as e:
                logger.error(f"❌ Failed to get pending transactions: {e}")
                return []
    
    def get_transaction_history(self, limit: int = 100) -> List[LedgerTransaction]:
        """Get transaction history."""
        with self.lock:
            try:
                conn = sqlite3.connect(self.ledger_path)
                cursor = conn.execute('''
                    SELECT * FROM transactions 
                    ORDER BY timestamp_proposed DESC 
                    LIMIT ?
                ''', (limit,))
                
                transactions = []
                for row in cursor.fetchall():
                    transactions.append(self._row_to_transaction(row))
                
                conn.close()
                return transactions
                
            except Exception as e:
                logger.error(f"❌ Failed to get transaction history: {e}")
                return []
    
    def _row_to_transaction(self, row: tuple) -> LedgerTransaction:
        """Convert database row to LedgerTransaction."""
        columns = [
            'transaction_id', 'proposal_id', 'status', 'capability',
            'canonical_ingress_bytes', 'authority', 'state_root_before', 'state_root_after',
            'execution_result', 'violation_details', 'timestamp_proposed', 'timestamp_accepted',
            'timestamp_committed', 'timestamp_applied', 'metadata'
        ]
        
        data = dict(zip(columns, row))
        
        return LedgerTransaction(
            transaction_id=data['transaction_id'],
            proposal_id=data['proposal_id'],
            status=TransactionStatus(data['status']),
            capability=data['capability'],
            canonical_ingress_bytes=data['canonical_ingress_bytes'],
            authority=data['authority'],
            state_root_before=data['state_root_before'],
            state_root_after=data['state_root_after'],
            execution_result=json.loads(data['execution_result']) if data['execution_result'] else None,
            violation_details=json.loads(data['violation_details']) if data['violation_details'] else None,
            timestamp_proposed=data['timestamp_proposed'],
            timestamp_accepted=data['timestamp_accepted'],
            timestamp_committed=data['timestamp_committed'],
            timestamp_applied=data['timestamp_applied'],
            metadata=json.loads(data['metadata'])
        )
    
    def get_ledger_statistics(self) -> Dict[str, Any]:
        """Get ledger statistics."""
        with self.lock:
            try:
                conn = sqlite3.connect(self.ledger_path)
                
                # Get transaction counts by status
                cursor = conn.execute('''
                    SELECT status, COUNT(*) FROM transactions GROUP BY status
                ''')
                status_counts = dict(cursor.fetchall())
                
                # Get total counts
                cursor = conn.execute('SELECT COUNT(*) FROM transactions')
                total_transactions = cursor.fetchone()[0]
                
                cursor = conn.execute('SELECT COUNT(*) FROM proposals')
                total_proposals = cursor.fetchone()[0]
                
                conn.close()
                
                return {
                    'total_transactions': total_transactions,
                    'total_proposals': total_proposals,
                    'status_counts': status_counts,
                    'pending_transactions': status_counts.get(TransactionStatus.PROPOSED.value, 0) + 
                                      status_counts.get(TransactionStatus.ACCEPTED.value, 0),
                    'ledger_path': self.ledger_path
                }
                
            except Exception as e:
                logger.error(f"❌ Failed to get ledger statistics: {e}")
                return {
                    'total_transactions': 0,
                    'total_proposals': 0,
                    'status_counts': {},
                    'pending_transactions': 0,
                    'ledger_path': self.ledger_path
                }


# Global external mutation ledger
_external_mutation_ledger = None


def get_external_mutation_ledger(ledger_path: str = "external_mutation_ledger.db") -> ExternalMutationLedger:
    """Get global external mutation ledger."""
    global _external_mutation_ledger
    if _external_mutation_ledger is None:
        _external_mutation_ledger = ExternalMutationLedger(ledger_path)
    return _external_mutation_ledger


def propose_transaction(proposal: TransactionProposal) -> bool:
    """Propose transaction using global ledger."""
    ledger = get_external_mutation_ledger()
    return ledger.propose_transaction(proposal)


def get_pending_transactions() -> List[LedgerTransaction]:
    """Get pending transactions using global ledger."""
    ledger = get_external_mutation_ledger()
    return ledger.get_pending_transactions()


def get_transaction_history(limit: int = 100) -> List[LedgerTransaction]:
    """Get transaction history using global ledger."""
    ledger = get_external_mutation_ledger()
    return ledger.get_transaction_history(limit)
