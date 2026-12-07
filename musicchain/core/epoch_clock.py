"""
Symbolic Execution Epochs - EpochClock Implementation

This provides deterministic symbolic time for the MusicChain protocol:
- Ordered symbolic time
- Replay ordering
- Deterministic sequencing  
- Causality windows

This becomes the protocol time and execution timeline axis.
"""

import threading
import time
from typing import Optional, Dict, Any
from dataclasses import dataclass
import logging

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class EpochInfo:
    """Information about a specific epoch."""
    epoch: int
    timestamp: float
    previous_epoch_hash: Optional[str]
    epoch_data: Optional[Dict[str, Any]]


class EpochClock:
    """
    Symbolic Execution Epoch Clock
    
    Provides deterministic symbolic time that is separate from wall-clock time.
    Each epoch represents a discrete step in the protocol's execution timeline.
    """
    
    _instance = None
    _lock = threading.Lock()
    
    def __new__(cls):
        """Singleton pattern to ensure global epoch consistency."""
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
        return cls._instance
    
    def __init__(self):
        """Initialize the epoch clock."""
        if hasattr(self, '_initialized'):
            return
        
        self._epoch = 0
        self._epoch_history: Dict[int, EpochInfo] = {}
        self._lock = threading.RLock()
        self._start_time = time.time()
        self._epoch_data: Dict[str, Any] = {}
        self._initialized = True
        
        # Record genesis epoch
        self._record_epoch(0, None, {"type": "genesis"})
        
        logger.info("EpochClock initialized with genesis epoch 0")
    
    def next_epoch(self, epoch_data: Optional[Dict[str, Any]] = None) -> int:
        """
        Advance to the next epoch.
        
        Args:
            epoch_data: Optional data to associate with this epoch
            
        Returns:
            The new epoch number
        """
        with self._lock:
            self._epoch += 1
            current_time = time.time()
            
            # Calculate previous epoch hash
            previous_epoch_hash = self._compute_epoch_hash(self._epoch - 1)
            
            # Record the epoch
            self._record_epoch(self._epoch, previous_epoch_hash, epoch_data)
            
            logger.debug(f"Advanced to epoch {self._epoch}")
            return self._epoch
    
    def current_epoch(self) -> int:
        """Get the current epoch number."""
        with self._lock:
            return self._epoch
    
    def get_epoch_info(self, epoch: int) -> Optional[EpochInfo]:
        """
        Get information about a specific epoch.
        
        Args:
            epoch: The epoch number to query
            
        Returns:
            EpochInfo if found, None otherwise
        """
        with self._lock:
            return self._epoch_history.get(epoch)
    
    def get_epoch_range(self, start_epoch: int, end_epoch: int) -> list[EpochInfo]:
        """
        Get a range of epoch information.
        
        Args:
            start_epoch: Start epoch (inclusive)
            end_epoch: End epoch (exclusive)
            
        Returns:
            List of EpochInfo objects
        """
        with self._lock:
            return [
                self._epoch_history[epoch]
                for epoch in range(start_epoch, min(end_epoch, self._epoch + 1))
                if epoch in self._epoch_history
            ]
    
    def get_epochs_since(self, since_epoch: int) -> list[EpochInfo]:
        """
        Get all epochs since a specific epoch.
        
        Args:
            since_epoch: The epoch to start from (inclusive)
            
        Returns:
            List of EpochInfo objects
        """
        return self.get_epoch_range(since_epoch, self._epoch + 1)
    
    def validate_epoch_sequence(self, epochs: list[int]) -> bool:
        """
        Validate that a sequence of epochs is valid.
        
        Args:
            epochs: List of epoch numbers to validate
            
        Returns:
            True if the sequence is valid, False otherwise
        """
        with self._lock:
            if not epochs:
                return True
            
            # Check that all epochs exist
            for epoch in epochs:
                if epoch not in self._epoch_history:
                    return False
            
            # Check that epochs are in order
            sorted_epochs = sorted(epochs)
            return epochs == sorted_epochs
    
    def get_epoch_hash(self, epoch: int) -> Optional[str]:
        """
        Get the hash for a specific epoch.
        
        Args:
            epoch: The epoch number
            
        Returns:
            Epoch hash if found, None otherwise
        """
        epoch_info = self.get_epoch_info(epoch)
        if epoch_info:
            return self._compute_epoch_hash(epoch)
        return None
    
    def reset_to_epoch(self, epoch: int) -> bool:
        """
        Reset the clock to a specific epoch (for replay purposes).
        
        Args:
            epoch: The epoch to reset to
            
        Returns:
            True if successful, False otherwise
        """
        with self._lock:
            if epoch not in self._epoch_history:
                return False
            
            self._epoch = epoch
            logger.info(f"Reset EpochClock to epoch {epoch}")
            return True
    
    def get_statistics(self) -> Dict[str, Any]:
        """
        Get epoch clock statistics.
        
        Returns:
            Dictionary with statistics
        """
        with self._lock:
            current_time = time.time()
            uptime = current_time - self._start_time
            
            return {
                "current_epoch": self._epoch,
                "total_epochs": len(self._epoch_history),
                "uptime_seconds": uptime,
                "epochs_per_second": self._epoch / uptime if uptime > 0 else 0,
                "genesis_timestamp": self._epoch_history[0].timestamp if 0 in self._epoch_history else None,
                "last_epoch_timestamp": self._epoch_history[self._epoch].timestamp if self._epoch in self._epoch_history else None,
                "epoch_hash": self._compute_epoch_hash(self._epoch)
            }
    
    def _record_epoch(self, epoch: int, previous_hash: Optional[str], epoch_data: Optional[Dict[str, Any]]) -> None:
        """Record epoch information."""
        epoch_info = EpochInfo(
            epoch=epoch,
            timestamp=time.time(),
            previous_epoch_hash=previous_hash,
            epoch_data=epoch_data
        )
        self._epoch_history[epoch] = epoch_info
    
    def _compute_epoch_hash(self, epoch: int) -> str:
        """
        Compute hash for an epoch.
        
        Args:
            epoch: The epoch number
            
        Returns:
            Hex string of the epoch hash
        """
        if epoch not in self._epoch_history:
            return ""
        
        epoch_info = self._epoch_history[epoch]
        
        # Simple hash computation - in production this would use BLAKE3
        hash_material = f"{epoch}:{epoch_info.timestamp}:{epoch_info.previous_epoch_hash or ''}"
        return f"epoch_{hash(hash_material) & 0xffffffff:08x}"


# Global epoch clock instance
_epoch_clock = EpochClock()


def get_epoch_clock() -> EpochClock:
    """Get the global epoch clock instance."""
    return _epoch_clock


def next_epoch(epoch_data: Optional[Dict[str, Any]] = None) -> int:
    """
    Advance to the next epoch using the global clock.
    
    Args:
        epoch_data: Optional data to associate with this epoch
        
    Returns:
        The new epoch number
    """
    return _epoch_clock.next_epoch(epoch_data)


def current_epoch() -> int:
    """Get the current epoch from the global clock."""
    return _epoch_clock.current_epoch()


def get_epoch_info(epoch: int) -> Optional[EpochInfo]:
    """Get epoch information from the global clock."""
    return _epoch_clock.get_epoch_info(epoch)


def validate_epoch_sequence(epochs: list[int]) -> bool:
    """Validate epoch sequence using the global clock."""
    return _epoch_clock.validate_epoch_sequence(epochs)


def get_epoch_statistics() -> Dict[str, Any]:
    """Get epoch clock statistics from the global clock."""
    return _epoch_clock.get_statistics()
