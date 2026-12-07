"""Python Orchestration Layer - API, pipelines, async coordination.

This is the untrusted orchestration layer that coordinates
with the trusted Rust core engine. Handles API, business logic,
and async pipeline management without touching critical operations.

Responsibilities:
- API layer (REST/WebSocket/GraphQL)
- Pipeline orchestration (batching, queues, retry)
- High-level state queries (delegated to Rust)
- Non-critical business logic (access control, rate limiting)
- Auth/session handling

CRITICAL: Python should NEVER do hashing, signing, state transitions,
or consensus logic. All critical operations delegated to Rust.
"""

import logging
import asyncio
import json
from typing import Any, Dict, List, Optional, Tuple, Union
from dataclasses import dataclass, asdict
from datetime import datetime, timedelta
import time
import uuid

# Try to import Rust core engine
RUST_ENGINE_AVAILABLE = False

try:
    # Import PyO3 bindings for Rust core
    import rust_engine_interface
    RUST_ENGINE_AVAILABLE = True
except ImportError:
    logging.warning("Rust core engine not available, falling back to simulation")

logger = logging.getLogger(__name__)


@dataclass
class Transaction:
    """Transaction from API."""
    __slots__ = ('tx_id', 'sender', 'receiver', 'amount', 'data', 'timestamp')
    
    tx_id: str
    sender: str
    receiver: str
    amount: float
    data: Dict[str, Any]
    timestamp: datetime


@dataclass
class PipelineTask:
    """Pipeline task for async processing."""
    __slots__ = ('task_id', 'task_type', 'data', 'priority', 'created_at', 'retry_count')
    
    task_id: str
    task_type: str  # "transition", "query", "batch"
    data: Dict[str, Any]
    priority: int
    created_at: datetime
    retry_count: int


@dataclass
class OrchestrationMetrics:
    """Orchestration layer metrics."""
    __slots__ = ('total_requests', 'total_pipeline_tasks', 'avg_response_time', 'error_rate')
    
    total_requests: int = 0
    total_pipeline_tasks: int = 0
    avg_response_time: float = 0.0
    error_rate: float = 0.0


class PythonOrchestrationEngine:
    """
    Python orchestration engine.
    
    Coordinates API requests and delegates critical
    operations to trusted Rust core engine.
    """
    
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """
        Initialize Python orchestration engine.
        
        Args:
            config: Configuration for orchestration layer
        """
        self.config = config or {}
        
        # Orchestration configuration
        self.max_concurrent_requests = self.config.get("max_concurrent_requests", 1000)
        self.batch_size = self.config.get("batch_size", 100)
        self.queue_timeout = self.config.get("queue_timeout", 30)  # seconds
        self.max_retries = self.config.get("max_retries", 3)
        self.enable_rate_limiting = self.config.get("enable_rate_limiting", True)
        self.rate_limit_per_minute = self.config.get("rate_limit_per_minute", 60)
        
        # Rust core engine
        self.rust_engine = None
        if RUST_ENGINE_AVAILABLE:
            rust_config = json.dumps(self.config.get("rust_config", {}))
            self.rust_engine = rust_engine_interface.PyRustCoreEngine.new(rust_config)
        
        # Async pipeline management
        self.task_queue = asyncio.Queue(maxsize=self.max_concurrent_requests * 2)
        self.processing_tasks: Dict[str, PipelineTask] = {}
        self.worker_semaphore = asyncio.Semaphore(self.max_concurrent_requests)
        
        # Rate limiting
        self.request_timestamps: List[datetime] = []
        
        # Performance tracking
        self.metrics = OrchestrationMetrics()
        
        # Thread safety
        self.lock = asyncio.Lock()
        
        logger.info(f"Initialized Python orchestration engine with rust_engine={RUST_ENGINE_AVAILABLE}")
    
    async def process_transaction(self, transaction: Transaction) -> Dict[str, Any]:
        """
        Process transaction through orchestration layer.
        
        Args:
            transaction: Transaction to process
            
        Returns:
            Processing result
        """
        try:
            start_time = time.time()
            
            # Rate limiting check
            if self.enable_rate_limiting and not await self._check_rate_limit():
                return {
                    'success': False,
                    'error': 'Rate limit exceeded',
                    'tx_id': transaction.tx_id
                }
            
            # Create pipeline task
            task = PipelineTask(
                task_id=str(uuid.uuid4()),
                task_type="transition",
                data=asdict(transaction),
                priority=1,  # Default priority
                created_at=datetime.utcnow(),
                retry_count=0
            )
            
            # Submit to pipeline
            result = await self._submit_pipeline_task(task)
            
            # Update metrics
            end_time = time.time()
            await self._update_metrics(end_time - start_time, result.get('success', False))
            
            return result
            
        except Exception as e:
            logger.error(f"Failed to process transaction {transaction.tx_id}: {e}")
            return {
                'success': False,
                'error': str(e),
                'tx_id': transaction.tx_id
            }
    
    async def process_batch_transactions(self, transactions: List[Transaction]) -> List[Dict[str, Any]]:
        """
        Process batch of transactions.
        
        Args:
            transactions: List of transactions to process
            
        Returns:
            List of processing results
        """
        try:
            start_time = time.time()
            
            # Create batch task
            batch_data = {
                'transactions': [asdict(tx) for tx in transactions],
                'batch_id': str(uuid.uuid4()),
                'created_at': datetime.utcnow().isoformat()
            }
            
            task = PipelineTask(
                task_id=str(uuid.uuid4()),
                task_type="batch",
                data=batch_data,
                priority=2,  # Higher priority for batches
                created_at=datetime.utcnow(),
                retry_count=0
            )
            
            # Submit batch task
            result = await self._submit_pipeline_task(task)
            
            # Update metrics
            end_time = time.time()
            await self._update_metrics(end_time - start_time, result.get('success', False))
            
            # Return individual results for batch
            if result.get('success', False) and 'results' in result:
                return result['results']
            else:
                return [{'success': False, 'error': result.get('error', 'Batch failed'), 'tx_id': tx.tx_id} for tx in transactions]
            
        except Exception as e:
            logger.error(f"Failed to process batch transactions: {e}")
            return [{'success': False, 'error': str(e), 'tx_id': tx.tx_id} for tx in transactions]
    
    async def query_state(self, key: str, include_proof: bool = False) -> Dict[str, Any]:
        """
        Query state from Rust core engine.
        
        Args:
            key: State key to query
            include_proof: Whether to include Merkle proof
            
        Returns:
            State query result
        """
        try:
            start_time = time.time()
            
            if not self.rust_engine:
                return {
                    'success': False,
                    'error': 'Rust engine not available',
                    'key': key
                }
            
            # Delegate to Rust core
            if include_proof:
                result_json = self.rust_engine.get_state_with_proof(key)
            else:
                result_json = self.rust_engine.get_state_root()
            
            result = json.loads(result_json)
            result['key'] = key
            result['query_time'] = time.time() - start_time
            
            # Update metrics
            await self._update_metrics(time.time() - start_time, result.get('success', True))
            
            return result
            
        except Exception as e:
            logger.error(f"Failed to query state for key {key}: {e}")
            return {
                'success': False,
                'error': str(e),
                'key': key
            }
    
    async def get_chain_state(self) -> Dict[str, Any]:
        """
        Get overall chain state.
        
        Returns:
            Chain state information
        """
        try:
            if not self.rust_engine:
                return {
                    'success': False,
                    'error': 'Rust engine not available'
                }
            
            # Get statistics from Rust core
            stats_json = self.rust_engine.get_statistics()
            stats = json.loads(stats_json)
            
            return {
                'success': True,
                'chain_state': stats,
                'timestamp': datetime.utcnow().isoformat()
            }
            
        except Exception as e:
            logger.error(f"Failed to get chain state: {e}")
            return {
                'success': False,
                'error': str(e)
            }
    
    async def verify_proof(self, proof_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Verify Merkle proof through Rust core.
        
        Args:
            proof_data: Proof data to verify
            
        Returns:
            Verification result
        """
        try:
            if not self.rust_engine:
                return {
                    'success': False,
                    'error': 'Rust engine not available'
                }
            
            # Delegate to Rust core
            proof_json = json.dumps(proof_data)
            result_json = self.rust_engine.verify_merkle_proof(proof_json)
            result = json.loads(result_json)
            
            return result
            
        except Exception as e:
            logger.error(f"Failed to verify proof: {e}")
            return {
                'success': False,
                'error': str(e)
            }
    
    async def _submit_pipeline_task(self, task: PipelineTask) -> Dict[str, Any]:
        """
        Submit task to async pipeline.
        
        Args:
            task: Pipeline task to submit
            
        Returns:
            Task processing result
        """
        try:
            async with self.lock:
                self.processing_tasks[task.task_id] = task
                self.metrics.total_pipeline_tasks += 1
            
            # Submit to queue
            await self.task_queue.put(task)
            
            # Wait for completion with timeout
            try:
                result = await asyncio.wait_for(
                    self._process_task_with_semaphore(task),
                    timeout=self.queue_timeout
                )
                return result
            except asyncio.TimeoutError:
                logger.error(f"Task {task.task_id} timed out")
                return {
                    'success': False,
                    'error': 'Task timeout',
                    'task_id': task.task_id
                }
            
        except Exception as e:
            logger.error(f"Failed to submit pipeline task {task.task_id}: {e}")
            return {
                'success': False,
                'error': str(e),
                'task_id': task.task_id
            }
    
    async def _process_task_with_semaphore(self, task: PipelineTask) -> Dict[str, Any]:
        """
        Process task with semaphore control.
        
        Args:
            task: Pipeline task to process
            
        Returns:
            Task processing result
        """
        async with self.worker_semaphore:
            return await self._execute_task(task)
    
    async def _execute_task(self, task: PipelineTask) -> Dict[str, Any]:
        """
        Execute task with retry logic.
        
        Args:
            task: Pipeline task to execute
            
        Returns:
            Task execution result
        """
        for attempt in range(self.max_retries + 1):
            try:
                if task.task_type == "transition":
                    return await self._execute_transition_task(task)
                elif task.task_type == "batch":
                    return await self._execute_batch_task(task)
                elif task.task_type == "query":
                    return await self._execute_query_task(task)
                else:
                    return {
                        'success': False,
                        'error': f'Unknown task type: {task.task_type}',
                        'task_id': task.task_id
                    }
            
            except Exception as e:
                if attempt == self.max_retries:
                    logger.error(f"Task {task.task_id} failed after {self.max_retries} attempts: {e}")
                    return {
                        'success': False,
                        'error': f'Failed after {self.max_retries} attempts: {e}',
                        'task_id': task.task_id
                    }
                else:
                    logger.warning(f"Task {task.task_id} attempt {attempt + 1} failed: {e}")
                    await asyncio.sleep(2 ** attempt)  # Exponential backoff
        
        return {
            'success': False,
            'error': 'Max retries exceeded',
            'task_id': task.task_id
        }
    
    async def _execute_transition_task(self, task: PipelineTask) -> Dict[str, Any]:
        """Execute single transition task."""
        if not self.rust_engine:
            return {
                'success': False,
                'error': 'Rust engine not available',
                'task_id': task.task_id
            }
        
        # Convert to CBOR and delegate to Rust
        transaction_data = task.data['transaction']
        transition_bytes = json.dumps(transaction_data).encode('utf-8')
        
        result_json = self.rust_engine.apply_transition(transition_bytes)
        result = json.loads(result_json)
        result['task_id'] = task.task_id
        
        return result
    
    async def _execute_batch_task(self, task: PipelineTask) -> Dict[str, Any]:
        """Execute batch task."""
        if not self.rust_engine:
            return {
                'success': False,
                'error': 'Rust engine not available',
                'task_id': task.task_id
            }
        
        # Process each transaction in batch
        batch_data = task.data
        transactions = batch_data['transactions']
        results = []
        
        for tx_data in transactions:
            transition_bytes = json.dumps(tx_data).encode('utf-8')
            result_json = self.rust_engine.apply_transition(transition_bytes)
            result = json.loads(result_json)
            results.append(result)
        
        return {
            'success': all(r.get('success', False) for r in results),
            'results': results,
            'batch_id': batch_data['batch_id'],
            'task_id': task.task_id
        }
    
    async def _execute_query_task(self, task: PipelineTask) -> Dict[str, Any]:
        """Execute query task."""
        if not self.rust_engine:
            return {
                'success': False,
                'error': 'Rust engine not available',
                'task_id': task.task_id
            }
        
        # Delegate query to Rust
        query_data = task.data
        key = query_data.get('key', '')
        include_proof = query_data.get('include_proof', False)
        
        if include_proof:
            result_json = self.rust_engine.get_state_with_proof(key)
        else:
            result_json = self.rust_engine.get_state_root()
        
        result = json.loads(result_json)
        result['task_id'] = task.task_id
        
        return result
    
    async def _check_rate_limit(self) -> bool:
        """Check if request is within rate limits."""
        if not self.enable_rate_limiting:
            return True
        
        now = datetime.utcnow()
        cutoff = now - timedelta(minutes=1)
        
        # Clean old timestamps
        self.request_timestamps = [
            ts for ts in self.request_timestamps if ts > cutoff
        ]
        
        # Check current rate
        if len(self.request_timestamps) >= self.rate_limit_per_minute:
            return False
        
        # Add current request
        self.request_timestamps.append(now)
        return True
    
    async def _update_metrics(self, response_time: float, success: bool) -> None:
        """Update orchestration metrics."""
        async with self.lock:
            self.metrics.total_requests += 1
            
            # Update average response time
            self.metrics.avg_response_time = (
                (self.metrics.avg_response_time * (self.metrics.total_requests - 1) + response_time) / 
                self.metrics.total_requests
            )
            
            # Update error rate
            if not success:
                self.metrics.error_rate = (
                    (self.metrics.error_rate * (self.metrics.total_requests - 1) + 1) / 
                    self.metrics.total_requests
                )
            else:
                self.metrics.error_rate = (
                    (self.metrics.error_rate * (self.metrics.total_requests - 1)) / 
                    self.metrics.total_requests
                )
    
    async def get_orchestration_statistics(self) -> Dict[str, Any]:
        """
        Get orchestration layer statistics.
        
        Returns:
            Statistics
        """
        async with self.lock:
            stats = {
                'total_requests': self.metrics.total_requests,
                'total_pipeline_tasks': self.metrics.total_pipeline_tasks,
                'avg_response_time_ms': self.metrics.avg_response_time * 1000,
                'error_rate_percent': self.metrics.error_rate * 100,
                'queue_size': self.task_queue.qsize(),
                'active_workers': self.max_concurrent_requests - self.worker_semaphore._value,
                'rust_engine_available': RUST_ENGINE_AVAILABLE,
                'rate_limiting_enabled': self.enable_rate_limiting,
                'rate_limit_per_minute': self.rate_limit_per_minute,
                'max_concurrent_requests': self.max_concurrent_requests,
                'batch_size': self.batch_size,
                'queue_timeout': self.queue_timeout,
                'max_retries': self.max_retries,
                'statistics_timestamp': datetime.utcnow().isoformat()
            }
            
            # Add Rust engine stats if available
            if self.rust_engine:
                rust_stats_json = self.rust_engine.get_statistics()
                stats['rust_engine_stats'] = json.loads(rust_stats_json)
            
            return stats
    
    async def start_pipeline_workers(self, num_workers: int = 10) -> None:
        """
        Start pipeline worker tasks.
        
        Args:
            num_workers: Number of worker tasks to start
        """
        logger.info(f"Starting {num_workers} pipeline workers")
        
        for i in range(num_workers):
            asyncio.create_task(self._pipeline_worker(f"worker-{i}"))
    
    async def _pipeline_worker(self, worker_name: str) -> None:
        """
        Pipeline worker task.
        
        Args:
            worker_name: Worker identifier
        """
        logger.info(f"Pipeline worker {worker_name} started")
        
        while True:
            try:
                # Get task from queue
                task = await self.task_queue.get()
                
                # Process task
                await self._execute_task(task)
                
                # Mark task as done
                self.task_queue.task_done()
                
                # Clean up completed task
                async with self.lock:
                    if task.task_id in self.processing_tasks:
                        del self.processing_tasks[task.task_id]
                
            except asyncio.CancelledError:
                logger.info(f"Pipeline worker {worker_name} cancelled")
                break
            except Exception as e:
                logger.error(f"Pipeline worker {worker_name} error: {e}")
                await asyncio.sleep(1)  # Prevent tight error loop


def create_python_orchestration_engine(config: Optional[Dict[str, Any]] = None) -> PythonOrchestrationEngine:
    """
    Convenience function to create Python orchestration engine.
    
    Args:
        config: Configuration for orchestration layer
        
    Returns:
        Initialized Python orchestration engine
    """
    return PythonOrchestrationEngine(config)


async def process_transaction_async(
    transaction: Transaction,
    config: Optional[Dict[str, Any]] = None
) -> Dict[str, Any]:
    """
    Convenience function to process transaction asynchronously.
    
    Args:
        transaction: Transaction to process
        config: Configuration for orchestration layer
        
    Returns:
        Processing result
    """
    engine = create_python_orchestration_engine(config)
    return await engine.process_transaction(transaction)
