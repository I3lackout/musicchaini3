"""
Append-Only Journaling

Replaces in-process memory with append-only historical universe ledger.

This changes philosophy from:
"database rows" → "historical universe ledger"

Only new causality is appended:
- No mutation
- No deletion  
- No overwrite
- Only append new history

This becomes the foundation for:
- Immutable history
- Audit proofs
- Consensus validation
- True replay verification
"""

import hashlib
import json
import time
from typing import Dict, Any, List, Optional, Tuple, Iterator
from dataclasses import dataclass, asdict
from enum import Enum
import logging
import threading

logger = logging.getLogger(__name__)


class JournalEntryType(Enum):
    """Types of journal entries."""
    TRANSITION_INSTANCE = "transition_instance"
    STATE_SNAPSHOT = "state_snapshot"
    STATE_TRANSITION = "state_transition"
    COMMITMENT_PROOF = "commitment_proof"
    AUTHORITY_EVENT = "authority_event"
    SYSTEM_EVENT = "system_event"


@dataclass(frozen=True)
class JournalEntry:
    """Immutable journal entry."""
    entry_id: str
    entry_type: JournalEntryType
    timestamp: float
    data: Dict[str, Any]
    entry_hash: str
    previous_entry_hash: Optional[str] = None
    signature: Optional[str] = None
    authority: Optional[str] = None
    
    def compute_entry_hash(self) -> str:
        """Compute hash of journal entry."""
        entry_data = {
            'entry_type': self.entry_type.value,
            'timestamp': self.timestamp,
            'data': self.data,
            'previous_entry_hash': self.previous_entry_hash,
            'authority': self.authority
        }
        
        entry_bytes = json.dumps(
            entry_data,
            sort_keys=True,
            separators=(',', ':')
        ).encode('utf-8')
        
        return hashlib.sha256(entry_bytes).hexdigest()
    
    def verify_entry_integrity(self) -> bool:
        """Verify journal entry integrity."""
        return self.entry_hash == self.compute_entry_hash()


@dataclass(frozen=True)
class JournalChain:
    """Immutable append-only journal chain."""
    entries: List[JournalEntry]
    chain_hash: str
    latest_entry_hash: str
    total_entries: int
    created_at: float
    
    def verify_chain_integrity(self) -> Tuple[bool, List[str]]:
        """
        Verify entire journal chain integrity.
        
        Returns:
            Tuple of (is_valid, error_messages)
        """
        errors = []
        
        for i, entry in enumerate(self.entries):
            # Verify entry integrity
            if not entry.verify_entry_integrity():
                errors.append(f"Entry {i} integrity verification failed")
            
            # Verify chain linkage
            if i > 0:
                expected_previous = self.entries[i-1].entry_hash
                if entry.previous_entry_hash != expected_previous:
                    errors.append(f"Entry {i} previous hash mismatch")
        
        # Verify chain hash
        computed_chain_hash = self.compute_chain_hash()
        if computed_chain_hash != self.chain_hash:
            errors.append("Chain hash verification failed")
        
        return len(errors) == 0, errors
    
    def compute_chain_hash(self) -> str:
        """Compute hash of entire chain."""
        if not self.entries:
            return hashlib.sha256(b"").hexdigest()
        
        # Hash all entry hashes
        all_hashes = [entry.entry_hash for entry in self.entries]
        combined = "".join(all_hashes)
        return hashlib.sha256(combined.encode()).hexdigest()
    
    def get_entries_by_type(
        self,
        entry_type: JournalEntryType,
        limit: Optional[int] = None
    ) -> List[JournalEntry]:
        """Get entries by type."""
        filtered = [e for e in self.entries if e.entry_type == entry_type]
        return filtered[-limit:] if limit else filtered
    
    def get_entries_by_authority(
        self,
        authority: str,
        limit: Optional[int] = None
    ) -> List[JournalEntry]:
        """Get entries by authority."""
        filtered = [e for e in self.entries if e.authority == authority]
        return filtered[-limit:] if limit else filtered
    
    def get_entries_since(
        self,
        timestamp: float,
        limit: Optional[int] = None
    ) -> List[JournalEntry]:
        """Get entries since timestamp."""
        filtered = [e for e in self.entries if e.timestamp >= timestamp]
        return filtered[-limit:] if limit else filtered


class AppendOnlyJournal:
    """
    Append-only journal for immutable history.
    
    This is the philosophical shift from mutable database
    to immutable historical universe ledger.
    """
    
    def __init__(self, journal_file: str = "musicchain_journal.jsonl"):
        """
        Initialize append-only journal.
        
        Args:
            journal_file: Path to journal file
        """
        self.journal_file = journal_file
        self.lock = threading.RLock()
        self.chain = self._load_existing_chain()
        
        logger.info(f"📜 Append-Only Journal initialized: {journal_file}")
        logger.info(f"📊 Loaded {len(self.chain.entries)} existing entries")
    
    def _load_existing_chain(self) -> JournalChain:
        """Load existing journal chain from file."""
        try:
            entries = []
            
            if not os.path.exists(self.journal_file):
                logger.info("📝 Creating new journal file")
                return JournalChain(
                    entries=[],
                    chain_hash=hashlib.sha256(b"").hexdigest(),
                    latest_entry_hash="",
                    total_entries=0,
                    created_at=time.time()
                )
            
            # Load entries from journal file
            with open(self.journal_file, 'r', encoding='utf-8') as f:
                for line_num, line in enumerate(f, 1):
                    line = line.strip()
                    if not line:
                        continue
                    
                    try:
                        entry_data = json.loads(line)
                        entry = JournalEntry(**entry_data)
                        
                        # Verify entry integrity
                        if entry.verify_entry_integrity():
                            entries.append(entry)
                        else:
                            logger.warning(f"⚠️ Skipping invalid entry at line {line_num}")
                            
                    except json.JSONDecodeError as e:
                        logger.error(f"❌ Invalid JSON at line {line_num}: {e}")
                    except Exception as e:
                        logger.error(f"❌ Error processing line {line_num}: {e}")
            
            # Compute chain properties
            chain_hash = self._compute_chain_hash_from_entries(entries)
            latest_entry_hash = entries[-1].entry_hash if entries else ""
            
            return JournalChain(
                entries=entries,
                chain_hash=chain_hash,
                latest_entry_hash=latest_entry_hash,
                total_entries=len(entries),
                created_at=time.time()
            )
            
        except Exception as e:
            logger.error(f"❌ Failed to load journal: {e}")
            return JournalChain(
                entries=[],
                chain_hash=hashlib.sha256(b"").hexdigest(),
                latest_entry_hash="",
                total_entries=0,
                created_at=time.time()
            )
    
    def _compute_chain_hash_from_entries(self, entries: List[JournalEntry]) -> str:
        """Compute chain hash from entries."""
        if not entries:
            return hashlib.sha256(b"").hexdigest()
        
        all_hashes = [entry.entry_hash for entry in entries]
        combined = "".join(all_hashes)
        return hashlib.sha256(combined.encode()).hexdigest()
    
    def append_entry(
        self,
        entry_type: JournalEntryType,
        data: Dict[str, Any],
        authority: Optional[str] = None,
        signature: Optional[str] = None
    ) -> Tuple[Optional[JournalEntry], Optional[str]]:
        """
        Append new entry to journal.
        
        Args:
            entry_type: Type of journal entry
            data: Entry data
            authority: Authority creating entry
            signature: Optional signature
            
        Returns:
            Tuple of (entry, error_message)
        """
        with self.lock:
            try:
                # Create new entry
                entry_id = hashlib.sha256(
                    f"{entry_type.value}_{time.time()}_{len(data)}".encode()
                ).hexdigest()
                
                entry = JournalEntry(
                    entry_id=entry_id,
                    entry_type=entry_type,
                    timestamp=time.time(),
                    data=data,
                    previous_entry_hash=self.chain.latest_entry_hash,
                    authority=authority,
                    signature=signature
                )
                
                # Compute entry hash
                entry_hash = entry.compute_entry_hash()
                entry = JournalEntry(
                    entry_id=entry.entry_id,
                    entry_type=entry.entry_type,
                    timestamp=entry.timestamp,
                    data=entry.data,
                    previous_entry_hash=entry.previous_entry_hash,
                    entry_hash=entry_hash,
                    authority=entry.authority,
                    signature=entry.signature
                )
                
                # Append to file
                self._append_to_file(entry)
                
                # Update chain in memory
                self.chain.entries.append(entry)
                self.chain.latest_entry_hash = entry_hash
                self.chain.total_entries += 1
                self.chain.chain_hash = self.chain.compute_chain_hash()
                
                logger.info(f"📝 Appended {entry_type.value} entry: {entry_id[:8]}...")
                return entry, None
                
            except Exception as e:
                logger.error(f"❌ Failed to append entry: {e}")
                return None, str(e)
    
    def _append_to_file(self, entry: JournalEntry) -> None:
        """Append entry to journal file."""
        entry_line = json.dumps(asdict(entry)) + "\n"
        
        # Ensure directory exists
        os.makedirs(os.path.dirname(self.journal_file), exist_ok=True)
        
        with open(self.journal_file, 'a', encoding='utf-8') as f:
            f.write(entry_line)
            f.flush()  # Ensure immediate write
    
    def append_transition_instance(
        self,
        transition_instance_id: str,
        transition_id: str,
        caused_by_capability: str,
        execution_epoch: int,
        canonical_input_hash: str,
        canonical_output_hash: Optional[str],
        commitment_hash: str,
        authority: str,
        status: str,
        additional_data: Optional[Dict[str, Any]] = None
    ) -> Tuple[Optional[JournalEntry], Optional[str]]:
        """
        Append transition instance to journal.
        """
        data = {
            'transition_instance_id': transition_instance_id,
            'transition_id': transition_id,
            'caused_by_capability': caused_by_capability,
            'execution_epoch': execution_epoch,
            'canonical_input_hash': canonical_input_hash,
            'canonical_output_hash': canonical_output_hash,
            'commitment_hash': commitment_hash,
            'authority': authority,
            'status': status,
            'additional_data': additional_data
        }
        
        return self.append_entry(
            entry_type=JournalEntryType.TRANSITION_INSTANCE,
            data=data,
            authority=authority
        )
    
    def append_state_snapshot(
        self,
        snapshot_id: str,
        state_root: str,
        parent_state_root: Optional[str],
        epoch: int,
        authority: str,
        snapshot_type: str,
        state_data: Dict[str, Any]
    ) -> Tuple[Optional[JournalEntry], Optional[str]]:
        """
        Append state snapshot to journal.
        """
        data = {
            'snapshot_id': snapshot_id,
            'state_root': state_root,
            'parent_state_root': parent_state_root,
            'epoch': epoch,
            'authority': authority,
            'snapshot_type': snapshot_type,
            'state_data': state_data
        }
        
        return self.append_entry(
            entry_type=JournalEntryType.STATE_SNAPSHOT,
            data=data,
            authority=authority
        )
    
    def append_state_transition(
        self,
        from_state_root: str,
        to_state_root: str,
        transition_instance_id: str,
        state_changes: Dict[str, Any]
    ) -> Tuple[Optional[JournalEntry], Optional[str]]:
        """
        Append state transition to journal.
        """
        data = {
            'from_state_root': from_state_root,
            'to_state_root': to_state_root,
            'transition_instance_id': transition_instance_id,
            'state_changes': state_changes
        }
        
        return self.append_entry(
            entry_type=JournalEntryType.STATE_TRANSITION,
            data=data
        )
    
    def get_chain(self) -> JournalChain:
        """Get current journal chain."""
        return self.chain
    
    def verify_journal_integrity(self) -> Tuple[bool, List[str]]:
        """Verify entire journal integrity."""
        return self.chain.verify_chain_integrity()
    
    def export_journal(self, export_path: str) -> bool:
        """
        Export journal to file.
        
        Args:
            export_path: Path to export file
            
        Returns:
            True if successful, False otherwise
        """
        try:
            export_data = {
                'chain': asdict(self.chain),
                'export_timestamp': time.time(),
                'version': '1.0'
            }
            
            with open(export_path, 'w', encoding='utf-8') as f:
                json.dump(export_data, f, indent=2, sort_keys=True)
            
            logger.info(f"📤 Exported journal with {self.chain.total_entries} entries")
            return True
            
        except Exception as e:
            logger.error(f"❌ Failed to export journal: {e}")
            return False
    
    def get_journal_statistics(self) -> Dict[str, Any]:
        """Get journal statistics."""
        if not self.chain.entries:
            return {
                'total_entries': 0,
                'entry_types': {},
                'authorities': [],
                'time_range': None,
                'chain_hash': self.chain.chain_hash,
                'integrity_valid': True
            }
        
        # Count entries by type
        type_counts = {}
        authority_counts = {}
        timestamps = []
        
        for entry in self.chain.entries:
            type_counts[entry.entry_type.value] = type_counts.get(entry.entry_type.value, 0) + 1
            if entry.authority:
                authority_counts[entry.authority] = authority_counts.get(entry.authority, 0) + 1
            timestamps.append(entry.timestamp)
        
        return {
            'total_entries': self.chain.total_entries,
            'entry_types': type_counts,
            'authorities': authority_counts,
            'time_range': {
                'earliest': min(timestamps),
                'latest': max(timestamps)
            },
            'chain_hash': self.chain.chain_hash,
            'latest_entry_hash': self.chain.latest_entry_hash,
            'integrity_valid': self.chain.verify_chain_integrity()[0]
        }


# Global journal instance
_journal = None


def get_journal() -> AppendOnlyJournal:
    """Get global append-only journal."""
    global _journal
    if _journal is None:
        _journal = AppendOnlyJournal()
    return _journal


def append_transition_instance(
    transition_instance_id: str,
    transition_id: str,
    caused_by_capability: str,
    execution_epoch: int,
    canonical_input_hash: str,
    canonical_output_hash: Optional[str],
    commitment_hash: str,
    authority: str,
    status: str,
    additional_data: Optional[Dict[str, Any]] = None
) -> Tuple[Optional[JournalEntry], Optional[str]]:
    """Append transition instance using global journal."""
    journal = get_journal()
    return journal.append_transition_instance(
        transition_instance_id, transition_id, caused_by_capability,
        execution_epoch, canonical_input_hash, canonical_output_hash,
        commitment_hash, authority, status, additional_data
    )


def append_state_snapshot(
    snapshot_id: str,
    state_root: str,
    parent_state_root: Optional[str],
    epoch: int,
    authority: str,
    snapshot_type: str,
    state_data: Dict[str, Any]
) -> Tuple[Optional[JournalEntry], Optional[str]]:
    """Append state snapshot using global journal."""
    journal = get_journal()
    return journal.append_state_snapshot(
        snapshot_id, state_root, parent_state_root,
        epoch, authority, snapshot_type, state_data
    )
