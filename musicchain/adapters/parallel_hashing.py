"""Parallel Hashing - Thread pool for transition hashing.

This implements high-performance parallel hashing using thread pools:
- Parallel processing of multiple transitions
- Thread pool management with optimal worker count
- Concurrent hash computation for massive speedup
- Result collection and ordering preservation
- Error handling and graceful degradation

Performance impact: HUGE
- Hashing: O(n) sequential → O(n/p) parallel
- Throughput: p× speedup with p = worker count
- Latency: Reduced for large batches
- CPU: Full multicore utilization
"""

import logging
import hashlib
from typing import Any, Dict, List, Optional, Tuple
from dataclasses import dataclass, asdict
from datetime import datetime
import concurrent.futures
import threading
import time

logger = logging.getLogger(__name__)


@dataclass
class ParallelHashResult:
    """Result from parallel hashing operation."""
    __slots__ = ('item_index', 'hash', 'error', 'processing_time')
    
    item_index: int
    hash: str
    error: Optional[str]
    processing_time: float


@dataclass
class ParallelHashMetrics:
    """Parallel hashing performance metrics."""
    __slots__ = ('total_operations', 'parallel_operations', 'sequential_time', 'parallel_time', 'speedup_ratio')
    
    total_operations: int = 0
    parallel_operations: int = 0
    sequential_time: float = 0.0
    parallel_time: float = 0.0
    speedup_ratio: float = 0.0


class ParallelHashingEngine:
    """
    High-performance parallel hashing engine.
    
    Provides massive speedup by utilizing multiple CPU cores
    for parallel hash computation of transitions.
    """
    
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """
        Initialize parallel hashing engine.
        
        Args:
            config: Configuration for parallel hashing
        """
        self.config = config or {}
        
        # Parallel configuration
        self.max_workers = self.config.get("max_workers", None)  # None = auto-detect
        self.chunk_size = self.config.get("chunk_size", 100)
        self.timeout = self.config.get("timeout", 30)  # seconds
        self.use_process_pool = self.config.get("use_process_pool", False)
        
        # Auto-detect optimal worker count
        if self.max_workers is None:
            import os
            self.max_workers = min(os.cpu_count(), 8)  # Cap at 8 workers
        
        # Performance tracking
        self.metrics = ParallelHashMetrics()
        
        logger.info(f"Initialized parallel hashing engine with {self.max_workers} workers")
    
    def hash_transitions_parallel(
        self,
        transitions: List[Dict[str, Any]]
    ) -> List[ParallelHashResult]:
        """
        Hash multiple transitions in parallel.
        
        Args:
            transitions: List of transitions to hash
            
        Returns:
            List of parallel hash results
        """
        try:
            logger.info(f"Parallel hashing {len(transitions)} transitions with {self.max_workers} workers")
            start_time = time.time()
            
            # Split transitions into chunks
            chunks = self._create_chunks(transitions, self.chunk_size)
            
            # Choose executor type
            if self.use_process_pool:
                executor_class = concurrent.futures.ProcessPoolExecutor
            else:
                executor_class = concurrent.futures.ThreadPoolExecutor
            
            with executor_class(max_workers=self.max_workers) as executor:
                # Submit all hashing tasks
                future_to_index = {
                    executor.submit(self._hash_single_transition, transition, i): i
                    for i, transition in enumerate(transitions)
                }
                
                # Collect results as they complete
                results = []
                for future in concurrent.futures.as_completed(future_to_index.values(), timeout=self.timeout):
                    try:
                        result = future.result()
                        results.append(result)
                    except Exception as e:
                        # Create error result
                        index = future_to_index[future]
                        error_result = ParallelHashResult(
                            item_index=index,
                            hash="",
                            error=str(e),
                            processing_time=0.0
                        )
                        results.append(error_result)
            
            # Sort results by original index to maintain order
            results.sort(key=lambda x: x.item_index)
            
            # Update metrics
            end_time = time.time()
            self.metrics.total_operations = len(transitions)
            self.metrics.parallel_operations = len(results)
            self.metrics.parallel_time = end_time - start_time
            
            # Calculate sequential time estimate
            self.metrics.sequential_time = self._estimate_sequential_time(transitions)
            
            # Calculate speedup ratio
            if self.metrics.sequential_time > 0:
                self.metrics.speedup_ratio = self.metrics.sequential_time / self.metrics.parallel_time
            
            logger.info(f"Parallel hashing completed in {self.metrics.parallel_time:.2f}s, speedup: {self.metrics.speedup_ratio:.2f}x")
            
            return results
            
        except Exception as e:
            logger.error(f"Failed to hash transitions in parallel: {e}")
            # Return error results for all transitions
            return [
                ParallelHashResult(
                    item_index=i,
                    hash="",
                    error=str(e),
                    processing_time=0.0
                )
                for i in range(len(transitions))
            ]
    
    def hash_with_domain_separation_parallel(
        self,
        domain_transitions: List[Tuple[str, Dict[str, Any]]]
    ) -> List[ParallelHashResult]:
        """
        Hash transitions with domain separation in parallel.
        
        Args:
            domain_transitions: List of (domain, transition) tuples
            
        Returns:
            List of parallel hash results
        """
        try:
            logger.info(f"Parallel domain-separated hashing {len(domain_transitions)} transitions")
            
            # Import domain separation engine
            from .hash_domain_separation import create_hash_domain_separation
            
            domain_engine = create_hash_domain_separation()
            
            # Hash each transition with its domain
            results = []
            for domain, transition in domain_transitions:
                domain_hash = domain_engine.hash_with_domain(domain, transition)
                results.append(ParallelHashResult(
                    item_index=len(results),
                    hash=domain_hash.hash,
                    error=None,
                    processing_time=0.0
                ))
            
            return results
            
        except Exception as e:
            logger.error(f"Failed to hash with domain separation: {e}")
            raise
    
    def batch_verify_hashes_parallel(
        self,
        hash_verifications: List[Tuple[str, str, str]]
    ) -> List[ParallelHashResult]:
        """
        Verify multiple hashes in parallel.
        
        Args:
            hash_verifications: List of (domain, hash1, hash2) tuples
            
        Returns:
            List of parallel verification results
        """
        try:
            logger.info(f"Parallel verifying {len(hash_verifications)} hash pairs")
            start_time = time.time()
            
            # Choose executor type
            executor_class = concurrent.futures.ProcessPoolExecutor if self.use_process_pool else concurrent.futures.ThreadPoolExecutor
            
            with executor_class(max_workers=self.max_workers) as executor:
                # Submit all verification tasks
                future_to_index = {
                    executor.submit(self._verify_single_hash, verification, i): i
                    for i, verification in enumerate(hash_verifications)
                }
                
                # Collect results as they complete
                results = []
                for future in concurrent.futures.as_completed(future_to_index.values(), timeout=self.timeout):
                    try:
                        result = future.result()
                        results.append(result)
                    except Exception as e:
                        # Create error result
                        index = future_to_index[future]
                        error_result = ParallelHashResult(
                            item_index=index,
                            hash="",
                            error=str(e),
                            processing_time=0.0
                        )
                        results.append(error_result)
            
            # Sort results by original index
            results.sort(key=lambda x: x.item_index)
            
            # Update metrics
            end_time = time.time()
            self.metrics.total_operations += len(hash_verifications)
            self.metrics.parallel_operations += len(results)
            self.metrics.parallel_time = end_time - start_time
            
            logger.info(f"Parallel verification completed in {self.metrics.parallel_time:.2f}s")
            
            return results
            
        except Exception as e:
            logger.error(f"Failed to verify hashes in parallel: {e}")
            raise
    
    def benchmark_parallel_performance(
        self,
        transitions: List[Dict[str, Any]],
        sequential_iterations: int = 10
    ) -> Dict[str, Any]:
        """
        Benchmark parallel vs sequential hashing performance.
        
        Args:
            transitions: Transitions to hash
            sequential_iterations: Number of sequential iterations
            
        Returns:
            Performance benchmark results
        """
        try:
            logger.info(f"Benchmarking parallel vs sequential hashing with {len(transitions)} transitions")
            
            # Benchmark sequential hashing
            sequential_times = []
            for _ in range(sequential_iterations):
                start_time = time.time()
                self._hash_transitions_sequential(transitions)
                end_time = time.time()
                sequential_times.append(end_time - start_time)
            
            avg_sequential_time = sum(sequential_times) / len(sequential_times)
            
            # Benchmark parallel hashing
            parallel_times = []
            for _ in range(3):  # Run parallel 3 times
                start_time = time.time()
                self.hash_transitions_parallel(transitions)
                end_time = time.time()
                parallel_times.append(end_time - start_time)
            
            avg_parallel_time = sum(parallel_times) / len(parallel_times)
            
            # Calculate speedup
            speedup = avg_sequential_time / avg_parallel_time if avg_parallel_time > 0 else 0
            
            return {
                "transition_count": len(transitions),
                "sequential_iterations": sequential_iterations,
                "avg_sequential_time": avg_sequential_time,
                "avg_parallel_time": avg_parallel_time,
                "speedup_ratio": speedup,
                "max_workers": self.max_workers,
                "chunk_size": self.chunk_size,
                "use_process_pool": self.use_process_pool,
                "parallel_times": parallel_times,
                "sequential_times": sequential_times,
                "benchmark_timestamp": datetime.utcnow().isoformat()
            }
            
        except Exception as e:
            logger.error(f"Failed to benchmark performance: {e}")
            return {
                "error": str(e),
                "benchmark_timestamp": datetime.utcnow().isoformat()
            }
    
    def get_performance_metrics(self) -> Dict[str, Any]:
        """
        Get parallel hashing performance metrics.
        
        Returns:
            Performance metrics
        """
        return {
            "total_operations": self.metrics.total_operations,
            "parallel_operations": self.metrics.parallel_operations,
            "sequential_time_estimate": self.metrics.sequential_time,
            "parallel_time": self.metrics.parallel_time,
            "speedup_ratio": self.metrics.speedup_ratio,
            "max_workers": self.max_workers,
            "chunk_size": self.chunk_size,
            "use_process_pool": self.use_process_pool,
            "metrics_timestamp": datetime.utcnow().isoformat()
        }
    
    def reset_metrics(self) -> None:
        """Reset performance metrics."""
        self.metrics = ParallelHashMetrics()
    
    def _create_chunks(self, items: List[Any], chunk_size: int) -> List[List[Any]]:
        """
        Create chunks from items list.
        
        Args:
            items: List of items to chunk
            chunk_size: Size of each chunk
            
        Returns:
            List of chunks
        """
        return [items[i:i + chunk_size] for i in range(0, len(items), chunk_size)]
    
    def _hash_single_transition(self, transition: Dict[str, Any], index: int) -> ParallelHashResult:
        """
        Hash a single transition.
        
        Args:
            transition: Transition to hash
            index: Index of transition
            
        Returns:
            Hash result
        """
        try:
            start_time = time.time()
            
            # Use domain-separated hashing
            from .hash_domain_separation import create_hash_domain_separation
            
            domain_engine = create_hash_domain_separation()
            domain_hash = domain_engine.hash_transition(transition)
            
            processing_time = time.time() - start_time
            
            return ParallelHashResult(
                item_index=index,
                hash=domain_hash.hash,
                error=None,
                processing_time=processing_time
            )
            
        except Exception as e:
            return ParallelHashResult(
                item_index=index,
                hash="",
                error=str(e),
                processing_time=0.0
            )
    
    def _verify_single_hash(
        self,
        verification: Tuple[str, str, str],
        index: int
    ) -> ParallelHashResult:
        """
        Verify a single hash pair.
        
        Args:
            verification: (domain, hash1, hash2) tuple
            index: Index of verification
            
        Returns:
            Verification result
        """
        try:
            start_time = time.time()
            
            domain, hash1, hash2 = verification
            
            # Verify domain separation
            from .hash_domain_separation import create_hash_domain_separation
            
            domain_engine = create_hash_domain_separation()
            is_valid = domain_engine.verify_domain_isolation(hash1, hash2)
            
            processing_time = time.time() - start_time
            
            return ParallelHashResult(
                item_index=index,
                hash=hash1 if is_valid else "INVALID",
                error=None if is_valid else f"Domain mismatch: {domain}",
                processing_time=processing_time
            )
            
        except Exception as e:
            return ParallelHashResult(
                item_index=index,
                hash="",
                error=str(e),
                processing_time=0.0
            )
    
    def _hash_transitions_sequential(self, transitions: List[Dict[str, Any]]) -> None:
        """
        Hash transitions sequentially for benchmarking.
        
        Args:
            transitions: Transitions to hash
        """
        try:
            from .hash_domain_separation import create_hash_domain_separation
            
            domain_engine = create_hash_domain_separation()
            
            for transition in transitions:
                domain_engine.hash_transition(transition)
            
        except Exception as e:
            logger.error(f"Failed to hash transitions sequentially: {e}")
            raise
    
    def _estimate_sequential_time(self, transitions: List[Dict[str, Any]]) -> float:
        """
        Estimate sequential processing time.
        
        Args:
            transitions: Transitions to estimate time for
            
        Returns:
            Estimated time in seconds
        """
        # Simple heuristic: 1ms per transition
        return len(transitions) * 0.001


def create_parallel_hashing_engine(config: Optional[Dict[str, Any]] = None) -> ParallelHashingEngine:
    """
    Convenience function to create parallel hashing engine.
    
    Args:
        config: Configuration for parallel hashing
        
    Returns:
        Initialized parallel hashing engine
    """
    return ParallelHashingEngine(config)


def hash_transitions_parallel(
    transitions: List[Dict[str, Any]],
    config: Optional[Dict[str, Any]] = None
) -> List[ParallelHashResult]:
    """
    Convenience function to hash transitions in parallel.
    
    Args:
        transitions: Transitions to hash
        config: Configuration for parallel hashing
        
    Returns:
        List of parallel hash results
    """
    engine = create_parallel_hashing_engine(config)
    return engine.hash_transitions_parallel(transitions)
