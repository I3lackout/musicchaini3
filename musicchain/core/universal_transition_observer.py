"""
Universal Transition Observer

Provides @observe_transition decorator for all modules.

Instead of per-module observation, this creates:
- One shared decorator/middleware
- Applied to: blockchain processor, interactions, playtime, trading, shop, membership
- All domains emit into: Transition Journal (same schema, same epoch clock, same state root model)

This turns "multiple systems observing themselves" into "ONE causal log"
"""

import functools
import time
import hashlib
from typing import Dict, Any, Callable, Optional, Union, List
from dataclasses import dataclass, asdict
from enum import Enum
import logging
import inspect

logger = logging.getLogger(__name__)


class ObservationScope(Enum):
    """Scopes for transition observation."""
    PRE_EXECUTION = "pre_execution"
    POST_EXECUTION = "post_execution"
    ERROR = "error"
    LIFECYCLE = "lifecycle"
    PERFORMANCE = "performance"


@dataclass(frozen=True)
class TransitionObservation:
    """Universal transition observation record."""
    observation_id: str
    transition_instance_id: str
    module_name: str
    function_name: str
    scope: ObservationScope
    timestamp: float
    execution_epoch: int
    state_root: Optional[str]
    data: Dict[str, Any]
    performance_metrics: Optional[Dict[str, Any]] = None
    error_info: Optional[Dict[str, Any]] = None
    
    def compute_observation_hash(self) -> str:
        """Compute hash of observation."""
        obs_data = {
            'observation_id': self.observation_id,
            'transition_instance_id': self.transition_instance_id,
            'module_name': self.module_name,
            'function_name': self.function_name,
            'scope': self.scope.value,
            'timestamp': self.timestamp,
            'execution_epoch': self.execution_epoch,
            'state_root': self.state_root,
            'data': self.data
        }
        obs_bytes = json.dumps(
            obs_data,
            sort_keys=True,
            separators=(',', ':')
        ).encode('utf-8')
        return hashlib.sha256(obs_bytes).hexdigest()


class UniversalTransitionObserver:
    """
    Universal observer for all transitions across all modules.
    
    This creates single causal log instead of multiple
    independent observation systems.
    """
    
    def __init__(self):
        """Initialize universal transition observer."""
        self.observations: List[TransitionObservation] = []
        self.observation_stats: Dict[str, Any] = {}
        
        # Import required modules
        try:
            from .epoch_clock import current_epoch
            self.current_epoch = current_epoch
        except ImportError:
            self.current_epoch = lambda: int(time.time())
        
        try:
            from .state_snapshots import get_state_manager
            self.get_state_manager = get_state_manager
        except ImportError:
            self.get_state_manager = None
        
        try:
            from .append_only_journal import get_journal
            self.get_journal = get_journal
        except ImportError:
            self.get_journal = None
        
        logger.info("👁️ Universal Transition Observer initialized")
    
    def observe_transition(
        self,
        transition_instance_id: str,
        scope: ObservationScope,
        data: Dict[str, Any],
        performance_metrics: Optional[Dict[str, Any]] = None,
        error_info: Optional[Dict[str, Any]] = None
    ) -> TransitionObservation:
        """
        Create universal transition observation.
        
        Args:
            transition_instance_id: ID of transition instance
            scope: Observation scope
            data: Observation data
            performance_metrics: Optional performance metrics
            error_info: Optional error information
            
        Returns:
            TransitionObservation record
        """
        # Generate observation ID
        observation_id = hashlib.sha256(
            f"{transition_instance_id}_{scope.value}_{time.time()}".encode()
        ).hexdigest()
        
        # Get current execution epoch
        execution_epoch = self.current_epoch()
        
        # Get current state root if available
        state_root = None
        if self.get_state_manager:
            state_manager = self.get_state_manager()
            if state_manager:
                state_root = state_manager.current_state_root
        
        # Get calling module and function info
        frame = inspect.currentframe()
        module_name = "unknown"
        function_name = "unknown"
        
        # Walk up stack to find actual caller (not this observer)
        for i in range(1, 10):  # Max 10 frames up
            if frame and frame.f_back:
                frame = frame.f_back
                if frame.f_code and frame.f_code.co_filename:
                    filename = frame.f_code.co_filename
                    if "universal_transition_observer" not in filename:
                        module_name = frame.f_globals.get('__name__', 'unknown')
                        function_name = frame.f_code.co_name if frame.f_code else 'unknown'
                        break
            else:
                break
        
        # Create observation
        observation = TransitionObservation(
            observation_id=observation_id,
            transition_instance_id=transition_instance_id,
            module_name=module_name,
            function_name=function_name,
            scope=scope,
            timestamp=time.time(),
            execution_epoch=execution_epoch,
            state_root=state_root,
            data=data,
            performance_metrics=performance_metrics,
            error_info=error_info
        )
        
        # Store observation
        self.observations.append(observation)
        
        # Log observation
        logger.debug(f"👁️ {scope.value.upper()}: {module_name}.{function_name} - {transition_instance_id[:8]}...")
        
        # Append to journal if available
        if self.get_journal:
            try:
                journal = self.get_journal()
                journal.append_entry(
                    entry_type=JournalEntryType.AUTHORITY_EVENT,  # Using existing type
                    data=asdict(observation),
                    authority="universal_observer"
                )
            except Exception as e:
                logger.warning(f"Failed to append observation to journal: {e}")
        
        return observation
    
    def get_observations_by_transition(
        self,
        transition_instance_id: str,
        limit: Optional[int] = None
    ) -> List[TransitionObservation]:
        """Get all observations for specific transition."""
        observations = [
            obs for obs in self.observations
            if obs.transition_instance_id == transition_instance_id
        ]
        
        if limit:
            observations = observations[-limit:]
        
        return observations
    
    def get_observations_by_module(
        self,
        module_name: str,
        limit: Optional[int] = None
    ) -> List[TransitionObservation]:
        """Get all observations for specific module."""
        observations = [
            obs for obs in self.observations
            if obs.module_name == module_name
        ]
        
        if limit:
            observations = observations[-limit:]
        
        return observations
    
    def get_observations_by_scope(
        self,
        scope: ObservationScope,
        limit: Optional[int] = None
    ) -> List[TransitionObservation]:
        """Get all observations for specific scope."""
        observations = [
            obs for obs in self.observations
            if obs.scope == scope
        ]
        
        if limit:
            observations = observations[-limit:]
        
        return observations
    
    def get_observation_statistics(self) -> Dict[str, Any]:
        """Get statistics about observations."""
        if not self.observations:
            return {
                'total_observations': 0,
                'observations_by_scope': {},
                'observations_by_module': {},
                'time_range': None,
                'performance_summary': {}
            }
        
        # Count by scope
        scope_counts = {}
        for obs in self.observations:
            scope_name = obs.scope.value
            scope_counts[scope_name] = scope_counts.get(scope_name, 0) + 1
        
        # Count by module
        module_counts = {}
        for obs in self.observations:
            module_name = obs.module_name
            module_counts[module_name] = module_counts.get(module_name, 0) + 1
        
        # Time range
        timestamps = [obs.timestamp for obs in self.observations]
        
        # Performance summary
        performance_obs = [obs for obs in self.observations if obs.performance_metrics]
        performance_summary = {}
        if performance_obs:
            total_time = sum(obs.performance_metrics.get('execution_time_ms', 0) for obs in performance_obs)
            performance_summary = {
                'total_performance_observations': len(performance_obs),
                'total_execution_time_ms': total_time,
                'average_execution_time_ms': total_time / len(performance_obs)
            }
        
        return {
            'total_observations': len(self.observations),
            'observations_by_scope': scope_counts,
            'observations_by_module': module_counts,
            'time_range': {
                'earliest': min(timestamps),
                'latest': max(timestamps)
            },
            'performance_summary': performance_summary
        }
    
    def export_observations(self, filepath: str) -> bool:
        """Export observations to file."""
        try:
            export_data = {
                'observations': [asdict(obs) for obs in self.observations],
                'statistics': self.get_observation_statistics(),
                'export_timestamp': time.time(),
                'version': '1.0'
            }
            
            import json
            with open(filepath, 'w') as f:
                json.dump(export_data, f, indent=2, sort_keys=True)
            
            logger.info(f"📤 Exported {len(self.observations)} observations to {filepath}")
            return True
            
        except Exception as e:
            logger.error(f"❌ Failed to export observations: {e}")
            return False


# Global observer instance
_universal_observer = UniversalTransitionObserver()


def get_universal_observer() -> UniversalTransitionObserver:
    """Get global universal transition observer."""
    return _universal_observer


def observe_transition(
    transition_instance_id_param: str = "transition_instance_id",
    include_performance: bool = True,
    include_error_handling: bool = True
):
    """
    Universal transition observer decorator.
    
    This decorator can be applied to any function that handles transitions
    across any module to create unified causal journal stream.
    
    Args:
        transition_instance_id_param: Name of parameter containing transition instance ID
        include_performance: Whether to collect performance metrics
        include_error_handling: Whether to wrap with error handling
    """
    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            # Extract transition instance ID from parameters
            transition_instance_id = None
            
            # Try to get from kwargs first
            if transition_instance_id_param in kwargs:
                transition_instance_id = kwargs[transition_instance_id_param]
            else:
                # Try to get from args (inspect function signature)
                sig = inspect.signature(func)
                param_names = list(sig.parameters.keys())
                if transition_instance_id_param in param_names:
                    param_index = param_names.index(transition_instance_id_param)
                    if param_index < len(args):
                        transition_instance_id = args[param_index]
            
            # Generate fallback ID if not found
            if not transition_instance_id:
                transition_instance_id = hashlib.sha256(
                    f"{func.__name__}_{time.time()}".encode()
                ).hexdigest()[:16]
            
            start_time = time.time()
            
            # Pre-execution observation
            pre_obs = _universal_observer.observe_transition(
                transition_instance_id=transition_instance_id,
                scope=ObservationScope.PRE_EXECUTION,
                data={
                    'function': func.__name__,
                    'args_count': len(args),
                    'kwargs_keys': list(kwargs.keys()),
                    'module': func.__module__
                }
            )
            
            try:
                # Execute function with performance tracking
                if include_performance:
                    perf_start = time.time()
                    result = func(*args, **kwargs)
                    perf_end = time.time()
                    
                    performance_metrics = {
                        'execution_time_ms': (perf_end - perf_start) * 1000,
                        'function_name': func.__name__,
                        'module_name': func.__module__
                    }
                else:
                    result = func(*args, **kwargs)
                    performance_metrics = None
                
                # Post-execution observation
                post_obs = _universal_observer.observe_transition(
                    transition_instance_id=transition_instance_id,
                    scope=ObservationScope.POST_EXECUTION,
                    data={
                        'function': func.__name__,
                        'success': True,
                        'result_type': type(result).__name__ if result else 'None'
                    },
                    performance_metrics=performance_metrics
                )
                
                return result
                
            except Exception as e:
                if include_error_handling:
                    # Error observation
                    error_obs = _universal_observer.observe_transition(
                        transition_instance_id=transition_instance_id,
                        scope=ObservationScope.ERROR,
                        data={
                            'function': func.__name__,
                            'error_type': type(e).__name__,
                            'error_message': str(e)
                        },
                        error_info={
                            'exception_type': type(e).__name__,
                            'exception_message': str(e),
                            'traceback': traceback.format_exc()
                        }
                    )
                
                # Re-raise exception
                raise
        
        return wrapper
    return decorator


# Import required modules for decorator
try:
    from .append_only_journal import JournalEntryType
except ImportError:
    # Fallback for testing
    class JournalEntryType:
        AUTHORITY_EVENT = "authority_event"

import traceback
import json
