from __future__ import annotations

import json
import logging
import os
import threading
from decimal import Decimal
from datetime import datetime
from typing import Any, Dict, Optional, Union

from musicchain.graph.economic_graph_engine import EconomicGraphEngine
from musicchain.graph.economic_graph_engine import create_economic_engine


def _canonical_json_dumps(obj: Any) -> str:
    """Canonical JSON serialization with normalized Decimal encoding for cryptographic determinism."""
    def decimal_encoder(o):
        if isinstance(o, Decimal):
            # Use normalized decimal representation for cryptographic determinism
            # This ensures consistent formatting across Python versions and environments
            # Format: remove trailing zeros, use exponential notation for very small/large numbers
            normalized = o.normalize()
            # For very small numbers that might use scientific notation, use fixed decimal format
            if normalized.as_tuple().exponent < -10 or normalized.as_tuple().exponent > 10:
                # Use scientific notation for extreme values but ensure consistent formatting
                return format(normalized, 'f').rstrip('0').rstrip('.') if '.' in format(normalized, 'f') else format(normalized, 'f')
            else:
                # Use fixed-point notation for normal range values
                return format(normalized, 'f').rstrip('0').rstrip('.') if '.' in format(normalized, 'f') else str(normalized)
        raise TypeError(f"Object of type {type(o)} is not JSON serializable")
    
    return json.dumps(obj, sort_keys=True, default=decimal_encoder)
from musicchain.graph.economic_graph_models import (
    EconomicMode,
    EdgeType,
    NodeType,
    TemporalEconEdge,
    TemporalEconState,
)

logger = logging.getLogger(__name__)


def _session_dialect(session: Any) -> str:
    """Resolve SQLAlchemy dialect from session (Flask-SQLAlchemy safe)."""
    bind = None
    if session is not None:
        try:
            bind = session.get_bind()
        except Exception:
            bind = getattr(session, "bind", None)
    if bind is None:
        try:
            from extensions import db
            bind = db.engine
        except Exception:
            pass
    name = (getattr(getattr(bind, "dialect", None), "name", "") or "").lower()
    if name in ("mysql", "mariadb"):
        return "mysql"
    return name or "sqlite"


def _is_mysql_session(session: Any) -> bool:
    return _session_dialect(session) == "mysql"


def _unwrap_session(session: Any) -> Any:
    """Return underlying SQLAlchemy Session (Flask scoped_session is callable)."""
    if session is None:
        return None
    registry = getattr(session, "registry", None)
    if registry is not None and callable(session):
        return session()
    return session


def _session_in_transaction(session: Any) -> bool:
    """Detect active transaction without calling scoped_session.in_transaction()."""
    sess = _unwrap_session(session)
    if sess is None:
        return False
    if hasattr(sess, "in_transaction"):
        try:
            return bool(sess.in_transaction())
        except Exception:
            pass
    get_txn = getattr(sess, "get_transaction", None)
    if callable(get_txn):
        try:
            return get_txn() is not None
        except Exception:
            pass
    return False


# Deterministic protocol versioning
PROTOCOL_VERSION = "econ-v1.2.0"
ENGINE_VERSION = "v3.0"
KERNEL_VERSION = "v2_real_with_tiers"

# Global hot state cache for performance
_protocol_state: Optional[TemporalEconState] = None
_state_version: int = 0
_last_snapshot_epoch: int = 0
_last_edge_hash: Optional[str] = None  # For Merkleized integrity

# Replay lock to prevent concurrent writes during reconstruction
_replay_lock_mutex = threading.Lock()
_replay_lock_version: int = 0
_replay_lock_identifier: Optional[str] = None  # For distributed Redis lock
_using_local_replay_lock: bool = False
_redis_lock_fallback_warned: bool = False


_ACTION_TO_EDGE: Dict[str, EdgeType] = {
    "Like": EdgeType.LIKE,
    "Boost": EdgeType.BOOST,
    "TrackFollow": EdgeType.FOLLOW,
    "Download": EdgeType.DOWNLOAD,
    "Comment": EdgeType.COMMENT,
}

# Global engine instance for caching and consistency
_engine_instance: Optional[EconomicGraphEngine] = None


def get_economic_engine() -> EconomicGraphEngine:
    """Get cached engine instance or create new one."""
    global _engine_instance
    if _engine_instance is None:
        _engine_instance = create_economic_engine()
    return _engine_instance


def reset_economic_engine_cache() -> None:
    """Clear cached engine (simulation / test isolation)."""
    global _engine_instance
    _engine_instance = None


def _compute_merkleized_edge_hash(
    edge: Dict[str, Any], 
    transition: Dict[str, Any], 
    prev_hash: Optional[str] = None
) -> str:
    """Compute Merkleized edge hash with previous hash linkage.
    
    Creates cryptographic audit chain: hash(prev_hash + edge + transition)
    """
    import hashlib
    
    # Prepare hash components
    components = []
    
    # Include previous hash for chain integrity
    if prev_hash:
        components.append(prev_hash)
    
    # Include edge data with canonical serialization for deterministic replay
    edge_json = _canonical_json_dumps(edge)
    components.append(edge_json)
    
    # Include transition data with canonical serialization for deterministic replay
    transition_json = _canonical_json_dumps(transition)
    components.append(transition_json)
    
    # Include protocol version for determinism
    components.append(PROTOCOL_VERSION)
    
    # Compute final hash
    hash_input = "".join(components).encode('utf-8')
    return hashlib.sha256(hash_input).hexdigest()


def _get_last_edge_hash(session: Any) -> Optional[str]:
    """Get hash of most recent edge for Merkleized integrity."""
    try:
        from sqlalchemy import text
    except Exception as exc:
        raise RuntimeError("SQLAlchemy text() is required for edge hash retrieval") from exc
    
    sql = text("""
        SELECT edge_hash 
        FROM economic_graph_edge_log 
        ORDER BY edge_sequence DESC 
        LIMIT 1
    """)
    
    result = session.execute(sql).fetchone()
    return result[0] if result else None


def _get_replay_lock_redis_url() -> str:
    """Resolve Redis URL for replay locking (state manager or REDIS_URL env)."""
    if hasattr(_state_manager, "redis_url"):
        return _state_manager.redis_url
    return os.environ.get("REDIS_URL", "redis://localhost:6379/0")


def _is_redis_connection_error(exc: Exception) -> bool:
    """True when Redis is unreachable (e.g. ECONNREFUSED), not when lock is held."""
    try:
        import redis

        if isinstance(exc, (redis.ConnectionError, redis.TimeoutError)):
            return True
    except ImportError:
        pass
    if isinstance(exc, (ConnectionError, OSError)):
        return True
    msg = str(exc).lower()
    return any(token in msg for token in ("connection refused", "econnrefused", "cannot connect"))


def _warn_redis_lock_fallback(error: Exception) -> None:
    global _redis_lock_fallback_warned
    if _redis_lock_fallback_warned:
        return
    _redis_lock_fallback_warned = True
    logger.warning(
        "Redis unavailable for distributed replay lock (%s); using in-process lock "
        "(safe for single-worker deployments; start Redis for multi-worker)",
        error,
    )


def _acquire_local_replay_lock() -> bool:
    """Acquire in-process replay lock (thread-safe, single-worker safe)."""
    global _replay_lock_version, _using_local_replay_lock
    if not _replay_lock_mutex.acquire(blocking=False):
        return False
    _replay_lock_version += 1
    _using_local_replay_lock = True
    logger.info("Acquired local replay lock version %s", _replay_lock_version)
    return True


def _release_local_replay_lock() -> None:
    """Release in-process replay lock."""
    global _using_local_replay_lock
    try:
        _replay_lock_mutex.release()
        logger.info("Released local replay lock version %s", _replay_lock_version)
    except RuntimeError:
        pass
    finally:
        _using_local_replay_lock = False


def _acquire_replay_lock() -> bool:
    """Acquire replay lock (Redis when available, else in-process fallback)."""
    global _replay_lock_identifier, _using_local_replay_lock

    # Local hot state does not require cross-worker coordination.
    if not isinstance(_state_manager, RedisBackedStateManager):
        return _acquire_local_replay_lock()

    try:
        import redis
        import uuid

        redis_url = _get_replay_lock_redis_url()
        redis_client = redis.from_url(redis_url, decode_responses=True)

        lock_identifier = str(uuid.uuid4())
        lock_key = "economic_replay_lock"
        lock_timeout = 300  # 5 minutes timeout

        acquired = redis_client.set(lock_key, lock_identifier, nx=True, ex=lock_timeout)

        if acquired:
            _replay_lock_identifier = lock_identifier
            _using_local_replay_lock = False
            logger.info("Acquired distributed replay lock: %s", lock_identifier[:8])
            return True

        logger.warning(
            "Failed to acquire distributed replay lock - another reconstruction in progress"
        )
        return False

    except ImportError:
        logger.warning("Redis package not installed; using in-process replay lock")
        return _acquire_local_replay_lock()
    except Exception as e:
        if _is_redis_connection_error(e):
            _warn_redis_lock_fallback(e)
            return _acquire_local_replay_lock()
        logger.error("Failed to acquire distributed replay lock: %s", e)
        return False


def _release_replay_lock() -> None:
    """Release replay lock (Redis or in-process fallback)."""
    global _replay_lock_identifier, _using_local_replay_lock

    if _using_local_replay_lock:
        _release_local_replay_lock()
        _replay_lock_identifier = None
        return

    try:
        import redis

        redis_url = _get_replay_lock_redis_url()
        redis_client = redis.from_url(redis_url, decode_responses=True)

        lock_key = "economic_replay_lock"

        lua_script = """
        local lock_key = KEYS[1]
        local expected_identifier = ARGV[1]
        local current_identifier = redis.call('GET', lock_key)

        if current_identifier == expected_identifier then
            return redis.call('DEL', lock_key)
        else
            return 0
        end
        """

        if _replay_lock_identifier:
            result = redis_client.eval(lua_script, 1, lock_key, _replay_lock_identifier)
            if result:
                logger.info("Released distributed replay lock: %s", _replay_lock_identifier[:8])
            else:
                logger.warning(
                    "Failed to release distributed replay lock - lock not owned or expired"
                )

    except ImportError:
        _release_local_replay_lock()
    except Exception as e:
        if _is_redis_connection_error(e):
            _release_local_replay_lock()
        else:
            logger.error("Failed to release distributed replay lock: %s", e)
    finally:
        _replay_lock_identifier = None
        _using_local_replay_lock = False


def _check_replay_lock() -> Optional[int]:
    """Check if replay lock is held (Redis-based or local fallback)."""
    if not isinstance(_state_manager, RedisBackedStateManager):
        return _replay_lock_version if _using_local_replay_lock else None

    try:
        import redis

        redis_url = _get_replay_lock_redis_url()
        redis_client = redis.from_url(redis_url, decode_responses=True)

        lock_key = "economic_replay_lock"
        lock_identifier = redis_client.get(lock_key)

        return 1 if lock_identifier else None

    except ImportError:
        return _replay_lock_version if _using_local_replay_lock else None
    except Exception as e:
        if _is_redis_connection_error(e):
            return _replay_lock_version if _using_local_replay_lock else None
        logger.error("Failed to check distributed replay lock: %s", e)
        return None


def _rebuild_protocol_state(session: Any) -> TemporalEconState:
    """Rebuild protocol state from database (no caching)."""
    try:
        from sqlalchemy import text
    except Exception as exc:
        raise RuntimeError("SQLAlchemy text() is required for state reconstruction") from exc
    
    # Acquire replay lock to prevent concurrent writes during reconstruction
    if not _acquire_replay_lock():
        raise RuntimeError("Failed to acquire replay lock - another reconstruction in progress")
    
    try:
        # Ensure all required tables exist
        ensure_state_snapshot_table(session)
        ensure_sequence_table(session)
        ensure_ecvm_persistence_table(session)
        
        # Try to load latest snapshot first with terminal edge hash
        snapshot_result = _load_latest_state_snapshot(session)
        
        # If no snapshot, start with empty state
        if snapshot_result is None:
            state = TemporalEconState()
            last_sequence = 0
            prev_hash = None  # No previous hash for genesis
            logger.info("No state snapshot found, starting from empty state")
        else:
            state, terminal_edge_hash = snapshot_result
            last_sequence = _get_last_snapshot_sequence(session)
            prev_hash = terminal_edge_hash  # CRITICAL: Use snapshot's terminal hash, not current DB head
            logger.info(f"Loaded state snapshot at sequence {last_sequence} with terminal hash {terminal_edge_hash[:8] if terminal_edge_hash else 'None'}")
        
        engine = get_economic_engine()
        
        # Load edges with transitions for replay verification
        sql = text("""
            SELECT edge_hash, edge_json, transition_json
            FROM economic_graph_edge_log 
            WHERE edge_sequence > :last_sequence
            ORDER BY edge_sequence ASC 
            LIMIT :limit
        """)
        
        result = session.execute(sql, {"last_sequence": last_sequence, "limit": 10000})
        
        # Batch streaming for better performance with sequential hash verification
        batch_size = 1000
        replay_count = 0
        batch = []
        
        for row in result:
            try:
                stored_edge_hash, edge_json, transition_json = row
                batch.append((stored_edge_hash, json.loads(edge_json), json.loads(transition_json)))
                
                # Process batch when it reaches batch size
                if len(batch) >= batch_size:
                    batch_count, prev_hash = _process_replay_batch(state, engine, batch, session, prev_hash)
                    replay_count += batch_count
                    batch = []
                    
            except Exception as e:
                logger.warning(f"Failed to load edge from log: {e}")
                continue
        
        # Process remaining edges in final batch
        if batch:
            batch_count, prev_hash = _process_replay_batch(state, engine, batch, session, prev_hash)
            replay_count += batch_count
        
        logger.info(f"Replayed {replay_count} edges from log using batch streaming")
        return state
        
    except Exception as e:
        logger.exception(f"Failed to rebuild protocol state: {e}")
        raise
    finally:
        # Always release the replay lock
        _release_replay_lock()


def _process_replay_batch(state: TemporalEconState, engine: EconomicGraphEngine, 
                         batch: list, session: Any, prev_hash: Optional[str] = None) -> tuple[int, str]:
    """Process a batch of edges for replay with optimized performance and proper chain verification.
    
    Returns:
        tuple: (batch_count, final_prev_hash) for sequential chain verification
    """
    batch_count = 0
    
    for stored_edge_hash, edge_data, stored_transition_data in batch:
        try:
            # Rebuild edge and apply to state (deterministic replay)
            edge = TemporalEconEdge.from_dict(edge_data)
            
            # Apply edge with full validation pipeline (reduce -> validate -> commit)
            transition = engine.apply_edge(state, edge)
            
            # CRITICAL SECURITY: Verify recomputed transition matches stored transition
            recomputed_transition_dict = transition.to_dict()
            if recomputed_transition_dict != stored_transition_data:
                raise RuntimeError(f"Transition integrity violation: stored transition differs from recomputed transition")
            
            # Verify Merkle hash chain integrity with sequential prev_hash
            computed_edge_hash = _compute_merkleized_edge_hash(edge_data, recomputed_transition_dict, prev_hash)
            if computed_edge_hash != stored_edge_hash:
                raise RuntimeError(f"Merkle hash chain integrity violation: computed {computed_edge_hash} != stored {stored_edge_hash}")
            
            # Update prev_hash for next edge in sequence
            prev_hash = stored_edge_hash
            batch_count += 1
            
        except Exception as e:
            logger.warning(f"Failed to replay edge in batch: {e}")
            continue
    
    return batch_count, prev_hash or ""


def compact_old_snapshots(session: Any, keep_count: int = 10) -> int:
    """Background maintenance: compact old snapshots to prevent database bloat.
    
    Args:
        session: Database session
        keep_count: Number of most recent snapshots to keep (default: 10)
        
    Returns:
        Number of snapshots removed
    """
    try:
        from sqlalchemy import text
    except Exception as exc:
        raise RuntimeError("SQLAlchemy text() is required for snapshot compaction") from exc
    
    sql = text("""
        DELETE FROM economic_graph_state_snapshot 
        WHERE id NOT IN (
            SELECT id FROM (
                SELECT id FROM economic_graph_state_snapshot 
                ORDER BY epoch_id DESC 
                LIMIT :keep_count
            ) AS recent
        )
    """)
    
    result = session.execute(sql, {"keep_count": keep_count})
    removed_count = result.rowcount
    
    if removed_count > 0:
        logger.info(f"Compacted {removed_count} old snapshots, keeping {keep_count} most recent")
    
    return removed_count


class HotStateManager:
    """Manages hot protocol state separate from cold ledger."""
    
    def __init__(self):
        self._state: Optional[TemporalEconState] = None
        self._version: int = 0
        self._last_applied_sequence: int = 0
        self._last_edge_hash: Optional[str] = None
        self._cached_edge_count: int = 0  # Optimized edge count tracking
        self._edge_count_dirty: bool = True  # Track if count needs recalculation
    
    def get_state(self, session: Any) -> TemporalEconState:
        """Get hot state, reconstructing if needed."""
        if self._state is None:
            from musicchain.adapters.economic_vm_startup import (
                ensure_startup_audit,
                require_economic_vm_operational,
            )

            ensure_startup_audit(session)
            require_economic_vm_operational()
            self._rebuild_from_ledger(session)
        return self._state
    
    def _rebuild_from_ledger(self, session: Any) -> None:
        """Rebuild hot state from cold ledger."""
        logger.info("Rebuilding hot state from cold ledger")
        self._state = _rebuild_protocol_state(session)
        self._version += 1
        self._last_applied_sequence = _get_last_snapshot_sequence(session)
        self._last_edge_hash = _get_last_edge_hash(session)
        
        # Initialize optimized edge count from ledger
        self._cached_edge_count = self._calculate_edge_count_from_ledger(session)
        self._edge_count_dirty = False
    
    def apply_edge(self, edge: Dict[str, Any], transition: Dict[str, Any], sequence: int) -> None:
        """Apply edge to hot state (no persistence)."""
        if self._state is None:
            raise RuntimeError("Hot state not initialized")
        
        # Apply edge with full validation pipeline and optimistic locking
        engine = get_economic_engine()
        edge_obj = TemporalEconEdge.from_dict(edge)
        
        # Store current version for optimistic locking
        expected_version = self._version
        
        # Apply edge with full validation
        transition_obj = engine.apply_edge(self._state, edge_obj)
        
        # Verify no concurrent modification occurred
        if expected_version != self._version:
            raise RuntimeError(f"Concurrent modification detected: expected version {expected_version}, got {self._version}")
        
        # Update tracking
        self._last_applied_sequence = sequence
        self._last_edge_hash = _compute_merkleized_edge_hash(edge, transition_obj.to_dict(), self._last_edge_hash)
        self._version += 1
        
        # Optimized edge count tracking
        self._cached_edge_count += 1
        self._edge_count_dirty = False
        
        logger.debug(f"Applied edge {sequence} to hot state, version {self._version}")
    
    def invalidate(self) -> None:
        """Invalidate hot state cache."""
        logger.info("Invalidating hot state cache")
        self._state = None
        self._version = 0
        self._last_applied_sequence = 0
        self._last_edge_hash = None
        self._cached_edge_count = 0
        self._edge_count_dirty = True
    
    def get_version(self) -> int:
        """Get current hot state version."""
        return self._version
    
    def get_last_applied_sequence(self) -> int:
        """Get last applied edge sequence."""
        return self._last_applied_sequence
    
    def get_cached_edge_count(self) -> int:
        """Get cached edge count (optimized)."""
        return self._cached_edge_count
    
    def mark_edge_count_dirty(self) -> None:
        """Mark edge count as needing recalculation."""
        self._edge_count_dirty = True
    
    def is_edge_count_dirty(self) -> bool:
        """Check if edge count needs recalculation."""
        return self._edge_count_dirty
    
    def _calculate_edge_count_from_ledger(self, session: Any) -> int:
        """Calculate edge count from ledger (optimized query)."""
        try:
            from sqlalchemy import text
        except Exception as exc:
            raise RuntimeError("SQLAlchemy text() is required for edge count calculation") from exc
        
        sql = text("SELECT COUNT(*) FROM economic_graph_edge_log")
        result = session.execute(sql).scalar()
        return result or 0


class RedisBackedStateManager:
    """Redis-backed state manager for multi-worker scaling."""
    
    def __init__(self, redis_url: str = "redis://localhost:6379/0"):
        self.redis_url = redis_url
        self._redis_client = None
        self._local_cache: Optional[TemporalEconState] = None
        self._cache_version: int = 0
        self._last_redis_version: int = 0
    
    def _get_redis_client(self):
        """Get Redis client (lazy initialization)."""
        if self._redis_client is None:
            try:
                import redis
                self._redis_client = redis.from_url(self.redis_url, decode_responses=True)
                # Test connection
                self._redis_client.ping()
                logger.info("Connected to Redis for state caching")
            except ImportError:
                logger.warning("Redis not available, falling back to local cache")
                self._redis_client = None
            except Exception as e:
                logger.error(f"Failed to connect to Redis: {e}")
                self._redis_client = None
        return self._redis_client
    
    def get_state(self, session: Any) -> TemporalEconState:
        """Get state from Redis cache or rebuild if needed."""
        redis_client = self._get_redis_client()
        
        if redis_client is None:
            # Fallback to local cache
            if self._local_cache is None:
                self._local_cache = _rebuild_protocol_state(session)
                self._cache_version += 1
            return self._local_cache
        
        # Try to get from Redis
        try:
            cached_state = redis_client.get("economic_state")
            cached_version = int(redis_client.get("economic_state_version") or "0")
            
            if cached_state and cached_version > self._last_redis_version:
                # Load from Redis
                state_data = json.loads(cached_state)
                self._local_cache = TemporalEconState.from_dict(state_data)
                self._last_redis_version = cached_version
                self._cache_version = cached_version
                logger.info(f"Loaded state from Redis, version {cached_version}")
                return self._local_cache
            
            # Rebuild and cache
            state = _rebuild_protocol_state(session)
            self._cache_to_redis(state, redis_client)
            return state
            
        except Exception as e:
            logger.error(f"Redis state retrieval failed: {e}")
            # Fallback to local rebuild
            if self._local_cache is None:
                self._local_cache = _rebuild_protocol_state(session)
            return self._local_cache
    
    def _cache_to_redis(self, state: TemporalEconState, redis_client) -> None:
        """Cache state to Redis with atomic version management."""
        try:
            state_json = _canonical_json_dumps(state.to_dict())
            
            # Atomic version increment and state update using Lua script
            lua_script = """
            local current_version = redis.call('GET', KEYS[2])
            local new_version = tonumber(current_version or '0') + 1
            
            -- Set state with new version atomically
            redis.call('SETEX', KEYS[1], ARGV[1], ARGV[2])
            redis.call('SET', KEYS[2], new_version)
            
            return new_version
            """
            
            result = redis_client.eval(lua_script, 2, "economic_state", "economic_state_version", 3600, state_json)
            new_version = int(result)
            
            # Update local tracking with atomic version
            self._local_cache = state
            self._last_redis_version = new_version
            self._cache_version = new_version
            logger.debug(f"Cached state to Redis with atomic version {new_version}")
        except Exception as e:
            logger.error(f"Failed to cache state to Redis: {e}")
    
    def invalidate(self) -> None:
        """Invalidate both Redis and local cache."""
        redis_client = self._get_redis_client()
        
        if redis_client:
            try:
                redis_client.delete("economic_state", "economic_state_version")
                logger.info("Invalidated Redis state cache")
            except Exception as e:
                logger.error(f"Failed to invalidate Redis cache: {e}")
        
        self._local_cache = None
        self._cache_version += 1
        logger.info("Invalidated local state cache")
    
    def update_state(self, state: TemporalEconState) -> None:
        """Update cached state after edge application with optimistic locking."""
        expected_version = self._cache_version
        
        # Update local cache
        self._local_cache = state
        self._cache_version += 1
        
        redis_client = self._get_redis_client()
        if redis_client:
            self._cache_to_redis(state, redis_client)


# Global state manager (can be swapped between implementations)
_state_manager: Union[HotStateManager, RedisBackedStateManager] = HotStateManager()


def get_state_manager() -> Union[HotStateManager, RedisBackedStateManager]:
    """Get current state manager implementation."""
    return _state_manager


def enable_redis_caching(redis_url: str = "redis://localhost:6379/0") -> bool:
    """Enable Redis-backed state caching for multi-worker scaling."""
    global _state_manager
    
    try:
        redis_manager = RedisBackedStateManager(redis_url)
        # Test connection
        redis_manager._get_redis_client()
        _state_manager = redis_manager
        logger.info("Switched to Redis-backed state management")
        return True
    except Exception as e:
        logger.error(f"Failed to enable Redis caching: {e}")
        return False


def disable_redis_caching() -> None:
    """Disable Redis caching, revert to local hot state."""
    global _state_manager
    _state_manager = HotStateManager()
    logger.info("Switched to local hot state management")


def get_hot_state(session: Any) -> TemporalEconState:
    """Get protocol state (Redis-backed or local)."""
    return _state_manager.get_state(session)


def apply_edge_to_hot_state(edge: Dict[str, Any], transition: Dict[str, Any], sequence: int, session: Any) -> None:
    """Apply edge to state (local only - Redis state must go through persistence pipeline).
    
    NOTE: Redis-backed state is non-deterministic cache only and must be updated
    through the authoritative persistence pipeline to maintain determinism.
    Direct Redis edge application would break replay integrity guarantees.
    """
    if isinstance(_state_manager, HotStateManager):
        _state_manager.apply_edge(edge, transition, sequence)
    else:
        # Redis-backed: DO NOT apply directly - this would break determinism
        # Redis state should only be updated via persistence pipeline + cache invalidation
        logger.warning("Redis-backed state manager detected - direct edge application skipped to maintain determinism")
        # Invalidate cache to force rebuild from authoritative ledger on next access
        _state_manager.invalidate()


def invalidate_hot_state() -> None:
    """Invalidate state cache (Redis-backed or local)."""
    _state_manager.invalidate()


def get_hot_state_version() -> int:
    """Get state version for debugging."""
    if isinstance(_state_manager, HotStateManager):
        return _state_manager.get_version()
    else:
        return getattr(_state_manager, '_cache_version', 0)


def get_cached_edge_count() -> int:
    """Get cached edge count (optimized)."""
    if isinstance(_state_manager, HotStateManager):
        return _state_manager.get_cached_edge_count()
    else:
        # Redis manager: calculate from ledger
        try:
            from sqlalchemy import text
            sql = text("SELECT COUNT(*) FROM economic_graph_edge_log")
            result = session.execute(sql).scalar()
            return result or 0
        except Exception:
            return 0


def get_computed_edge_count(session: Any) -> int:
    """Compute actual edge count from ledger for snapshot hash consistency."""
    try:
        from sqlalchemy import text
        sql = text("SELECT COUNT(*) FROM economic_graph_edge_log")
        result = session.execute(sql).scalar()
        return result or 0
    except Exception as e:
        logger.error(f"Failed to compute edge count from ledger: {e}")
        return 0


def mark_edge_count_dirty() -> None:
    """Mark edge count as needing recalculation."""
    if isinstance(_state_manager, HotStateManager):
        _state_manager.mark_edge_count_dirty()


def _allocate_edge_sequence(session: Any) -> int:
    """Allocate next edge sequence number with atomic increment and row locking."""
    try:
        from sqlalchemy import text
    except Exception as exc:
        raise RuntimeError("SQLAlchemy text() is required for sequence allocation") from exc
    
    if _is_mysql_session(session):
        # Use MySQL's atomic sequence allocation with row locking
        sql = text("""
            INSERT INTO economic_graph_edge_sequence (id, sequence_value)
            VALUES (1, 1)
            ON DUPLICATE KEY UPDATE sequence_value = LAST_INSERT_ID(sequence_value + 1)
        """)
        session.execute(sql)
        return session.execute(text("SELECT LAST_INSERT_ID()")).scalar()
    else:
        # SQLite version with row-level locking (fallback for older versions)
        # First try RETURNING, fallback to separate SELECT
        try:
            sql = text("""
                UPDATE economic_graph_edge_sequence 
                SET sequence_value = sequence_value + 1 
                WHERE id = 1
                RETURNING sequence_value
            """)
            result = session.execute(sql).fetchone()
            if result:
                return result[0]
        except Exception:
            # Fallback: UPDATE then SELECT
            update_sql = text("""
                UPDATE economic_graph_edge_sequence 
                SET sequence_value = sequence_value + 1 
                WHERE id = 1
            """)
            session.execute(update_sql)
            select_sql = text("SELECT sequence_value FROM economic_graph_edge_sequence WHERE id = 1")
            result = session.execute(select_sql).fetchone()
            return result[0] if result else 0


def _compute_snapshot_hash(snapshot_data: Dict[str, Any]) -> str:
    """Compute SHA256 hash of snapshot data for cryptographic provability.
    
    Implements Rn = SHA256(Serialize(Sn)) where snapshots become cryptographically provable.
    """
    import hashlib
    
    # Include protocol version for deterministic hashing
    snapshot_data_with_version = {
        **snapshot_data,
        "protocol_version": PROTOCOL_VERSION,
        "engine_version": ENGINE_VERSION,
        "kernel_version": KERNEL_VERSION
    }
    
    # Use canonical serialization for cryptographic provability
    snapshot_json = _canonical_json_dumps(snapshot_data_with_version)
    return hashlib.sha256(snapshot_json.encode('utf-8')).hexdigest()


def _compute_chained_snapshot_hash(snapshot_data: Dict[str, Any], prev_snapshot_hash: Optional[str] = None) -> str:
    """Compute chained snapshot hash for full historical provability.
    
    Implements: snapshot_n_hash = SHA256(snapshot_n + snapshot_n-1_hash)
    This creates a cryptographic chain of snapshots for complete historical provability.
    """
    import hashlib
    
    # Include protocol version and previous hash for chaining
    snapshot_data_with_version = {
        **snapshot_data,
        "protocol_version": PROTOCOL_VERSION,
        "engine_version": ENGINE_VERSION,
        "kernel_version": KERNEL_VERSION,
        "prev_snapshot_hash": prev_snapshot_hash
    }
    
    # Use canonical serialization for deterministic chaining
    snapshot_json = _canonical_json_dumps(snapshot_data_with_version)
    return hashlib.sha256(snapshot_json.encode('utf-8')).hexdigest()


def ensure_sequence_table(session: Any) -> None:
    """Create sequence allocation table."""
    try:
        from sqlalchemy import text
    except Exception as exc:
        raise RuntimeError("SQLAlchemy text() is required for sequence table") from exc
    
    if _is_mysql_session(session):
        ddl = """
        CREATE TABLE IF NOT EXISTS economic_graph_edge_sequence (
            id INT NOT NULL PRIMARY KEY,
            sequence_value BIGINT NOT NULL DEFAULT 0
        )
        """
    else:
        ddl = """
        CREATE TABLE IF NOT EXISTS economic_graph_edge_sequence (
            id INTEGER NOT NULL PRIMARY KEY,
            sequence_value INTEGER NOT NULL DEFAULT 0
        )
        """
    
    session.execute(text(ddl))
    
    # Initialize sequence if empty - dialect aware
    if _is_mysql_session(session):
        init_sql = text("""
            INSERT IGNORE INTO economic_graph_edge_sequence (id, sequence_value) VALUES (1, 0)
        """)
    else:
        init_sql = text("""
            INSERT OR IGNORE INTO economic_graph_edge_sequence (id, sequence_value) VALUES (1, 0)
        """)
    session.execute(init_sql)


def reconstruct_state_from_log(session: Any, limit: Optional[int] = 10000) -> TemporalEconState:
    """Legacy function - use _rebuild_protocol_state() instead.
    
    This function is kept for backward compatibility but should not be used.
    All state reconstruction should go through get_protocol_state() for proper caching.
    """
    logger.warning("reconstruct_state_from_log is deprecated. Use get_protocol_state() instead.")
    return _rebuild_protocol_state(session)


def _load_latest_state_snapshot(session: Any) -> Optional[tuple[TemporalEconState, Optional[str]]]:
    """Load most recent state snapshot with terminal edge hash for deterministic replay.
    
    Returns:
        tuple: (state, terminal_edge_hash) or None if no snapshot exists
    """
    try:
        from sqlalchemy import text
    except Exception as exc:
        raise RuntimeError("SQLAlchemy text() is required for snapshot loading") from exc
    
    sql = text("""
        SELECT state_json, edge_sequence, snapshot_hash, snapshot_terminal_edge_hash
        FROM economic_graph_state_snapshot 
        ORDER BY epoch_id DESC 
        LIMIT 1
    """)
    
    result = session.execute(sql).fetchone()
    
    if result is None:
        return None
    
    try:
        # Extract state from wrapper object - CRITICAL FIX
        snapshot_data = json.loads(result[0])
        stored_hash = result[2] if len(result) > 2 else None
        terminal_edge_hash = result[3] if len(result) > 3 else None

        if "snapshot_data" in snapshot_data:
            inner = snapshot_data["snapshot_data"]
            state_dict = inner.get("state", inner)
        else:
            state_dict = snapshot_data.get("state", snapshot_data)
        state = TemporalEconState.from_dict(state_dict)
        if stored_hash:
            logger.info("Loaded snapshot %s...", stored_hash[:8])
        return state, terminal_edge_hash
    except Exception as e:
        logger.error(f"Failed to load state snapshot: {e}")
        return None


def _get_last_snapshot_sequence(session: Any) -> int:
    """Get the edge sequence of the latest snapshot."""
    try:
        from sqlalchemy import text
    except Exception as exc:
        raise RuntimeError("SQLAlchemy text() is required for snapshot sequence") from exc
    
    sql = text("""
        SELECT edge_sequence 
        FROM economic_graph_state_snapshot 
        ORDER BY epoch_id DESC 
        LIMIT 1
    """)
    
    result = session.execute(sql).fetchone()
    return result[0] if result else 0


def _get_previous_snapshot_hash(session: Any) -> Optional[str]:
    """Get hash of most recent snapshot for chaining."""
    try:
        from sqlalchemy import text
    except Exception as exc:
        raise RuntimeError("SQLAlchemy text() is required for snapshot hash retrieval") from exc
    
    sql = text("""
        SELECT snapshot_hash 
        FROM economic_graph_state_snapshot 
        ORDER BY epoch_id DESC 
        LIMIT 1
    """)
    
    result = session.execute(sql).fetchone()
    return result[0] if result else None


def create_state_snapshot(session: Any, state: TemporalEconState, epoch_id: Optional[int] = None) -> bool:
    """Create epoch snapshot via atomic close_epoch (system root + QC + seal)."""
    from musicchain.adapters.epoch_finalization import close_epoch, _get_next_epoch_id

    if epoch_id is None:
        epoch_id = _get_next_epoch_id(session)
    result = close_epoch(session, state, epoch_id=epoch_id)
    return bool(result.get("success"))


def _to_decimal_dict(raw: Dict[str, Any]) -> Dict[str, Decimal]:
    return {
        "mccc": Decimal(str(raw.get("mccc", 0))),
        "fuel": Decimal(str(raw.get("fuel", 0))),
        "gas": Decimal(str(raw.get("gas", 0))),
        "itc": Decimal(str(raw.get("itc", 0))),
    }


def _to_decimal(value: Any) -> Decimal:
    if isinstance(value, Decimal):
        return value
    if value is None:
        return Decimal("0")
    return Decimal(str(value))


def calculate_resource_gain(
    action_type: str,
    play_seconds: float,
    listener: Any,
    creator: Any,
    action_time: Optional[Any] = None,
) -> Dict[str, Dict[str, Decimal]]:
    _edge, _transition, rewards = compute_tia_transition(
        action_type=action_type,
        play_seconds=play_seconds,
        listener=listener,
        creator=creator,
        action_time=action_time,
    )
    return rewards


def compute_tia_transition(
    action_type: str,
    play_seconds: float,
    listener: Any,
    creator: Any,
    action_time: Optional[Any] = None,
    state: Optional[TemporalEconState] = None,
) -> tuple[Dict[str, Any], Dict[str, Any], Dict[str, Dict[str, Decimal]]]:
    """Compute TIA transition with optional state injection for deterministic replay.
    
    Args:
        action_type: Type of interaction
        play_seconds: Duration of interaction
        listener: User performing action
        creator: User receiving action
        action_time: When action occurred
        state: Optional preloaded state for replay consistency
    """
    edge_type = _ACTION_TO_EDGE.get(action_type)
    if edge_type is None:
        raise ValueError(f"Unknown action_type: {action_type}")

    # Use provided state or create empty state
    if state is None:
        state = TemporalEconState()
        logger.debug("Created empty state for compute_tia_transition")
    else:
        logger.debug("Using provided state for compute_tia_transition")

    source_id = f"user:{listener.id}"
    target_id = f"user:{creator.id}"
    source_node = state.ensure_node(source_id, NodeType.USER)
    target_node = state.ensure_node(target_id, NodeType.USER)
    source_node.tier = getattr(listener, "badge", None) or "Iron"
    target_node.tier = getattr(creator, "badge", None) or "Iron"

    edge = TemporalEconEdge(
        source=source_id,
        target=target_id,
        event_type=edge_type,
        category="track_interactions",
        mode=EconomicMode.TRIAD,
        count=1,
        context={"play_seconds": play_seconds, "action_time": str(action_time) if action_time else None},
    )

    engine = get_economic_engine()
    transition = engine.reduce(state, edge)  # Use reduce for pure computation

    delta = transition.delta
    rewards = {
        "listener": _to_decimal_dict(delta.get("activist", {})),
        "creator": _to_decimal_dict(delta.get("creator", {})),
        "chain": _to_decimal_dict(delta.get("chain", {})),
    }

    return edge.to_dict(), transition.to_dict(), rewards


def ensure_state_snapshot_table(session: Any) -> None:
    """Create state snapshot table for incremental reconstruction."""
    try:
        from sqlalchemy import text
    except Exception as exc:
        raise RuntimeError("SQLAlchemy text() is required for state snapshots") from exc
    
    if _is_mysql_session(session):
        ddl = """
        CREATE TABLE IF NOT EXISTS economic_graph_state_snapshot (
            id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,
            epoch_id INT NOT NULL UNIQUE,
            snapshot_at DATETIME NOT NULL,
            edge_sequence BIGINT NOT NULL,
            state_json LONGTEXT NOT NULL,
            node_count INT DEFAULT 0,
            edge_count INT DEFAULT 0,
            protocol_version VARCHAR(16) DEFAULT '1.0',
            snapshot_hash VARCHAR(64),
            snapshot_terminal_edge_hash VARCHAR(64),
            INDEX idx_epoch_id (epoch_id),
            INDEX idx_snapshot_at (snapshot_at)
        )
        """
    else:
        ddl = """
        CREATE TABLE IF NOT EXISTS economic_graph_state_snapshot (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            epoch_id INTEGER NOT NULL UNIQUE,
            snapshot_at TEXT NOT NULL,
            edge_sequence INTEGER NOT NULL,
            state_json TEXT NOT NULL,
            node_count INTEGER DEFAULT 0,
            edge_count INTEGER DEFAULT 0,
            protocol_version TEXT DEFAULT '1.0',
            snapshot_hash TEXT,
            snapshot_terminal_edge_hash TEXT
        )
        """
        
        index_ddl = """
        CREATE INDEX IF NOT EXISTS idx_snapshot_epoch ON economic_graph_state_snapshot(epoch_id);
        CREATE INDEX IF NOT EXISTS idx_snapshot_at ON economic_graph_state_snapshot(snapshot_at);
        """
    
    session.execute(text(ddl))

    if _is_mysql_session(session):
        col_defs = (
            ("snapshot_kind", "VARCHAR(32) DEFAULT 'full'"),
            ("parent_epoch_id", "INT"),
            ("storage_compression", "VARCHAR(32)"),
        )
    else:
        col_defs = (
            ("snapshot_kind", "TEXT DEFAULT 'full'"),
            ("parent_epoch_id", "INTEGER"),
            ("storage_compression", "TEXT"),
        )

    for col, typedef in col_defs:
        try:
            session.execute(text(f"ALTER TABLE economic_graph_state_snapshot ADD COLUMN {col} {typedef}"))
        except Exception:
            pass

    if not _is_mysql_session(session):
        for index_sql in index_ddl.strip().split(';'):
            if index_sql.strip():
                session.execute(text(index_sql))


def ensure_ecvm_persistence_table(session: Any) -> None:
    """Create persistence table if missing (MySQL/SQLite compatible enough)."""
    try:
        from sqlalchemy import text
    except Exception as exc:
        raise RuntimeError("SQLAlchemy text() is required for ECVM persistence") from exc

    ddl_check = """
    SELECT COUNT(*) FROM information_schema.tables 
    WHERE table_name = 'economic_graph_edge_log'
    """
    
    # MySQL: one AUTO_INCREMENT column (edge_sequence PK), matching SQLite semantics
    if _is_mysql_session(session):
        ddl = """
        CREATE TABLE IF NOT EXISTS economic_graph_edge_log (
            edge_sequence BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,
            created_at DATETIME,
            source_id VARCHAR(64),
            target_id VARCHAR(64),
            category VARCHAR(64),
            event_type VARCHAR(64),
            edge_hash VARCHAR(64) UNIQUE,
            edge_json LONGTEXT,
            transition_json LONGTEXT,
            protocol_version VARCHAR(16) DEFAULT '1.0',
            quarantine_reason TEXT,
            epoch_id INT DEFAULT 1,
            INDEX idx_edge_hash (edge_hash),
            INDEX idx_source_target (source_id, target_id),
            INDEX idx_created_at (created_at),
            INDEX idx_event_type (event_type),
            INDEX idx_epoch_id (epoch_id)
        )
        """
    else:
        # SQLite: single AUTOINCREMENT column (edge_sequence is the primary key)
        ddl = """
        CREATE TABLE IF NOT EXISTS economic_graph_edge_log (
            edge_sequence INTEGER PRIMARY KEY AUTOINCREMENT,
            created_at TEXT,
            source_id TEXT,
            target_id TEXT,
            category TEXT,
            event_type TEXT,
            edge_hash TEXT UNIQUE,
            edge_json TEXT,
            transition_json TEXT,
            protocol_version TEXT DEFAULT '1.0',
            quarantine_reason TEXT,
            epoch_id INTEGER DEFAULT 1
        )
        """

    session.execute(text(ddl))


def persist_ecvm_edge_transition(
    session: Any,
    *,
    edge: Dict[str, Any],
    transition: Dict[str, Any],
    edge_hash: Optional[str] = None,
) -> Optional[int]:
    """Persist ECVM artifacts as a standalone row (no ORM model required).
    
    Returns:
        Allocated edge_sequence if persistence succeeded, None if failed
    """
    from musicchain.adapters.economic_vm_startup import (
        ensure_startup_audit,
        require_economic_vm_operational,
    )

    ensure_startup_audit(session)
    require_economic_vm_operational()

    try:
        from sqlalchemy import text
    except Exception as exc:
        raise RuntimeError("SQLAlchemy text() is required for ECVM persistence") from exc

    # Ensure all required tables exist
    ensure_state_snapshot_table(session)
    ensure_sequence_table(session)
    ensure_ecvm_persistence_table(session)

    from musicchain.adapters.simulation_mode import is_simulation_bypass, simulation_now_iso

    created_at = (
        simulation_now_iso("edge_log")
        if is_simulation_bypass()
        else datetime.utcnow().isoformat()
    )
    source_id = edge.get("source")
    target_id = edge.get("target")
    category = edge.get("category")
    event_type = edge.get("event_type")
    edge_json = json.dumps(edge, sort_keys=True, default=str)
    transition_json = json.dumps(transition, sort_keys=True, default=str)
    
    # Add protocol version
    protocol_version = PROTOCOL_VERSION
    quarantine_reason = transition.get("meta", {}).get("quarantine_reason")

    # Get previous edge hash for Merkleized integrity
    prev_edge_hash = _get_last_edge_hash(session)

    # Compute Merkleized edge hash (sequence will be allocated atomically in INSERT)
    edge_hash = _compute_merkleized_edge_hash(edge, transition, prev_edge_hash)

    # Get database dialect for proper INSERT syntax
    if _is_mysql_session(session):
        # Atomic INSERT with auto-increment sequence generation
        sql = text(
            """
            INSERT INTO economic_graph_edge_log (
                created_at, source_id, target_id, category, event_type, edge_hash, edge_json, transition_json, protocol_version, quarantine_reason
            ) VALUES (
                :created_at, :source_id, :target_id, :category, :event_type, :edge_hash, :edge_json, :transition_json, :protocol_version, :quarantine_reason
            )
            """
        )
    else:
        # SQLite version with RETURNING clause for atomic sequence allocation
        sql = text(
            """
            INSERT INTO economic_graph_edge_log (
                created_at, source_id, target_id, category, event_type, edge_hash, edge_json, transition_json, protocol_version, quarantine_reason
            ) VALUES (
                :created_at, :source_id, :target_id, :category, :event_type, :edge_hash, :edge_json, :transition_json, :protocol_version, :quarantine_reason
            )
            RETURNING edge_sequence
            """
        )

    try:
        if _is_mysql_session(session):
            # MySQL: edge_sequence is AUTO_INCREMENT PRIMARY KEY; LAST_INSERT_ID() is the sequence
            session.execute(
                sql,
                {
                    "created_at": created_at,
                    "source_id": source_id,
                    "target_id": target_id,
                    "category": category,
                    "event_type": event_type,
                    "edge_hash": edge_hash,
                    "edge_json": edge_json,
                    "transition_json": transition_json,
                    "protocol_version": protocol_version,
                    "quarantine_reason": quarantine_reason,
                },
            )
            
            # Get the auto-increment sequence that was allocated
            edge_sequence = session.execute(text("SELECT LAST_INSERT_ID()")).scalar()
            
            # Check for duplicate insertion
            affected_rows = session.execute(text("SELECT ROW_COUNT()")).scalar()
            if affected_rows == 0:
                logger.warning(f"Duplicate edge detected: {edge_hash}")
                return None
                
        else:
            # SQLite: Execute INSERT with RETURNING clause to get sequence atomically
            result = session.execute(
                sql,
                {
                    "created_at": created_at,
                    "source_id": source_id,
                    "target_id": target_id,
                    "category": category,
                    "event_type": event_type,
                    "edge_hash": edge_hash,
                    "edge_json": edge_json,
                    "transition_json": transition_json,
                    "protocol_version": protocol_version,
                    "quarantine_reason": quarantine_reason,
                },
            )
            
            # Get the sequence from RETURNING clause
            edge_sequence = result.scalar() if result else None
            if edge_sequence is not None and hasattr(edge_sequence, "__getitem__"):
                edge_sequence = edge_sequence[0]
        
        return edge_sequence
    except Exception as e:
        logger.exception(f"Failed to persist ECVM edge transition: {e}")
        return None


def commit_tia_interaction(
    session: Any,
    *,
    action_type: str,
    play_seconds: float,
    listener: Any,
    creator: Any,
    musicchain: Any,
    action_time: Optional[Any] = None,
) -> tuple[Dict[str, Dict[str, Decimal]], Dict[str, Any], Dict[str, Any]]:
    """Compute + commit a TIA via ECVM, then apply deltas to SQLAlchemy models.

    Returns:
        (rewards, edge_dict, transition_dict)
    """
    edge_type = _ACTION_TO_EDGE.get(action_type)
    if edge_type is None:
        raise ValueError(f"Unknown action_type: {action_type}")

    # Load hot state for performance
    state = get_hot_state(session)

    source_id = f"user:{listener.id}"
    target_id = f"user:{creator.id}"
    source_node = state.ensure_node(source_id, NodeType.USER)
    target_node = state.ensure_node(target_id, NodeType.USER)
    source_node.tier = getattr(listener, "badge", None) or "Iron"
    target_node.tier = getattr(creator, "badge", None) or "Iron"

    edge = TemporalEconEdge(
        source=source_id,
        target=target_id,
        event_type=edge_type,
        category="track_interactions",
        mode=EconomicMode.TRIAD,
        count=1,
        context={"play_seconds": play_seconds, "action_time": str(action_time) if action_time else None},
    )

    engine = get_economic_engine()  # Use cached engine
    transition = engine.reduce(state, edge)  # Use reduce for pure computation, not mutation

    if transition.meta.get("quarantined"):
        violations = transition.meta.get("violations")
        raise RuntimeError(f"ECVM transition quarantined: {violations}")

    delta = transition.delta
    rewards: Dict[str, Dict[str, Decimal]] = {
        "listener": _to_decimal_dict(delta.get("activist", {})),
        "creator": _to_decimal_dict(delta.get("creator", {})),
        "chain": _to_decimal_dict(delta.get("chain", {})),
    }

    edge_dict = edge.to_dict()
    transition_dict = transition.to_dict()

    # Validate balance underflow before applying
    _validate_balance_sufficiency(listener, rewards["listener"])

    # Atomic transaction boundary with nesting safety
    edge_sequence = None
    if _session_in_transaction(session):
        # Already in transaction, apply directly
        edge_sequence = persist_ecvm_edge_transition(
            session, edge=edge_dict, transition=transition_dict
        )

        if edge_sequence is None:
            raise RuntimeError("Failed to persist ECVM edge transition")

        # Apply deltas authoritatively to SQLAlchemy models
        _apply_rewards_authoritative(session, rewards, listener, creator, musicchain)
    else:
        # Start new transaction on the real Session object
        sess = _unwrap_session(session)
        with sess.begin():
            edge_sequence = persist_ecvm_edge_transition(
                session, edge=edge_dict, transition=transition_dict
            )

            if edge_sequence is None:
                raise RuntimeError("Failed to persist ECVM edge transition")

            # Apply deltas authoritatively to SQLAlchemy models
            _apply_rewards_authoritative(session, rewards, listener, creator, musicchain)
    
    # Invalidate hot state cache - treat as disposable and rebuild on demand (safer approach)
    invalidate_hot_state()

    return rewards, edge_dict, transition_dict


def _validate_balance_sufficiency(user: Any, rewards: Dict[str, Decimal]) -> None:
    """Validate user has sufficient balance for negative rewards."""
    for token, amount in rewards.items():
        if amount < 0:
            current_balance = _to_decimal(getattr(user, f"{token}_balance", 0))
            if current_balance + amount < 0:
                raise ValueError(f"Insufficient {token} balance: {current_balance} + {amount} < 0")


def _is_acting_as_musicchain() -> bool:
    """Check if current session is acting as MusicChain protocol account."""
    try:
        from flask import session as flask_session
        acting_as = flask_session.get("acting_as")
        return bool(acting_as and acting_as.get("role") == "musicchain")
    except Exception:
        return False


def _apply_rewards_authoritative(
    session: Any,
    rewards: Dict[str, Dict[str, Decimal]],
    listener: Any,
    creator: Any,
    musicchain: Any,
) -> None:
    """Authoritative reward application - single source of truth."""
    acting_as_musicchain = _is_acting_as_musicchain()

    for token in ["mccc", "fuel", "gas"]:
        listener_amt = rewards["listener"].get(token, Decimal("0"))
        creator_amt = rewards["creator"].get(token, Decimal("0"))
        chain_amt = rewards["chain"].get(token, Decimal("0"))

        if listener_amt:
            if acting_as_musicchain and musicchain is not None and listener_amt > 0:
                field = f"musicchain_balance_{token}"
                setattr(musicchain, field, Decimal(str(getattr(musicchain, field, 0))) + listener_amt)
            else:
                field = f"{token}_balance"
                setattr(listener, field, Decimal(str(getattr(listener, field, 0))) + listener_amt)

        if creator_amt:
            field = f"{token}_balance"
            setattr(creator, field, Decimal(str(getattr(creator, field, 0))) + creator_amt)

        if chain_amt and musicchain is not None:
            field = f"musicchain_balance_{token}"
            current = float(getattr(musicchain, field, 0) or 0)
            setattr(musicchain, field, round(current + float(chain_amt), 9))

    if musicchain is not None:
        session.add(musicchain)

def apply_rewards(rewards: Dict[str, Dict[str, Decimal]], listener: Any, creator: Any, musicchain: Any) -> None:
    """REMOVED: This function has been removed for protocol safety.
    
    All reward applications MUST go through commit_tia_interaction for proper
    transaction boundaries, audit logging, and deterministic replay.
    
    Using deprecated reward functions can lead to:
    - Double-spending vulnerabilities
    - Audit trail corruption
    - State inconsistency
    - Replay attacks
    
    Use commit_tia_interaction() instead.
    """
    raise RuntimeError(
        "apply_rewards has been removed for protocol safety. "
        "Use commit_tia_interaction() for all reward applications."
    )


def format_signed(value: Any, precision: int = 6, force_positive: bool = False) -> str:
    try:
        val = value if isinstance(value, Decimal) else Decimal(str(value))
    except Exception:
        val = Decimal("0")

    q = Decimal(f"1.{'0' * precision}")
    rounded = val.quantize(q)
    sign = "+" if rounded >= 0 else "-"
    abs_val = abs(rounded)
    if force_positive:
        return f"{sign}{abs_val:.{precision}f}"
    return f"{sign}{abs_val:.{precision}f}"
