"""
Determinism Verifier - Automated ledger equivalence test with snapshot→replay→hash equality validation.

This transforms the economic system from "advanced" to "cryptographically provable engine" by:
1. Taking snapshot N
2. Rebuilding state from scratch  
3. Replaying all edges
4. Asserting final state hash == snapshot hash
5. Verifying all Merkle hashes match
6. Ensuring transition deltas identical

This is the critical missing piece that makes the system self-verifying.
"""

import logging
import hashlib
import json
from typing import Any, Dict, Optional, Tuple, List
from datetime import datetime

from musicchain.graph.economic_graph_models import TemporalEconState
from musicchain.adapters.tia_rewards import (
    get_economic_engine,
    _load_latest_state_snapshot,
    _rebuild_protocol_state,
    _canonical_json_dumps,
    PROTOCOL_VERSION
)

logger = logging.getLogger(__name__)


class DeterminismVerificationResult:
    """Result of determinism verification with detailed failure analysis."""
    
    def __init__(self):
        self.success: bool = False
        self.snapshot_epoch: Optional[int] = None
        self.edges_verified: int = 0
        self.edges_failed: int = 0
        self.merkle_violations: List[str] = []
        self.transition_mismatches: List[str] = []
        self.state_hash_mismatch: bool = False
        self.verification_time_ms: int = 0
        self.error_details: Dict[str, Any] = {}
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert result to dictionary for logging/serialization."""
        return {
            "success": self.success,
            "snapshot_epoch": self.snapshot_epoch,
            "edges_verified": self.edges_verified,
            "edges_failed": self.edges_failed,
            "merkle_violations": self.merkle_violations,
            "transition_mismatches": self.transition_mismatches,
            "state_hash_mismatch": self.state_hash_mismatch,
            "verification_time_ms": self.verification_time_ms,
            "error_details": self.error_details
        }


class DeterminismVerifier:
    """Automated determinism verification for economic protocol runtime."""
    
    def __init__(self):
        self.engine = get_economic_engine()
    
    def verify_deterministic_replay(
        self, 
        session: Any,
        target_epoch: Optional[int] = None,
        max_edges: Optional[int] = None
    ) -> DeterminismVerificationResult:
        """
        Perform comprehensive determinism verification.
        
        Args:
            session: Database session
            target_epoch: Specific epoch to verify, or None for latest
            max_edges: Maximum edges to verify (for testing), or None for all
            
        Returns:
            DeterminismVerificationResult with detailed analysis
        """
        start_time = datetime.now()
        result = DeterminismVerificationResult()
        
        try:
            logger.info(f"Starting determinism verification for epoch {target_epoch or 'latest'}")
            
            # Step 1: Load target snapshot
            snapshot_result = self._load_target_snapshot(session, target_epoch)
            if snapshot_result is None:
                result.error_details["snapshot_load"] = "No snapshot found"
                logger.error("No snapshot found for verification")
                return result
            
            snapshot_state, snapshot_epoch, snapshot_hash, terminal_edge_hash = snapshot_result
            result.snapshot_epoch = snapshot_epoch
            
            logger.info(f"Loaded snapshot {snapshot_epoch} with hash {snapshot_hash[:8] if snapshot_hash else 'None'}")
            
            # Step 2: Create clean base state for replay (prevent double application)
            logger.info("Creating clean base state for replay...")
            
            # For proper determinism, replay must start from genesis/base state
            # NOT from rebuilt terminal state (which would double-apply transitions)
            base_state = self.engine.create_empty_state()
            
            # Load edges that should be replayed from genesis/base
            base_sql = text("""
                SELECT edge_hash, edge_json, transition_json, edge_sequence
                FROM economic_graph_edge_log 
                ORDER BY edge_sequence ASC
            """)
            
            if max_edges is not None:
                base_sql = text(f"{base_sql} LIMIT :max_edges")
            
            base_result = session.execute(base_sql, {"max_edges": max_edges})
            
            # Replay from base state to get correct terminal state
            terminal_state = self._replay_from_base_state(
                session, base_state, base_result, max_edges
            )
            
            # Now use the correctly built terminal state for verification
            rebuilt_state = terminal_state
            
            # Step 3: Verify state hash matches snapshot
            rebuilt_hash = self._compute_state_hash(rebuilt_state)
            if rebuilt_hash != snapshot_hash:
                result.state_hash_mismatch = True
                result.error_details["state_hash"] = {
                    "snapshot": snapshot_hash,
                    "rebuilt": rebuilt_hash
                }
                logger.error(f"State hash mismatch: snapshot={snapshot_hash[:8]}, rebuilt={rebuilt_hash[:8]}")
                return result
            
            # Step 4: Replay all edges and verify integrity
            logger.info("Replaying edges with integrity verification...")
            replay_result = self._replay_edges_with_verification(
                session, rebuilt_state, snapshot_epoch, terminal_edge_hash, max_edges
            )
            
            # Step 5: Consolidate results
            result.edges_verified = replay_result["edges_verified"]
            result.edges_failed = replay_result["edges_failed"]
            result.merkle_violations = replay_result["merkle_violations"]
            result.transition_mismatches = replay_result["transition_mismatches"]
            
            # Step 6: Determine overall success
            result.success = (
                not result.state_hash_mismatch
                and len(result.merkle_violations) == 0
                and len(result.transition_mismatches) == 0
                and result.edges_failed == 0
            )
            
            end_time = datetime.now()
            result.verification_time_ms = int((end_time - start_time).total_seconds() * 1000)
            
            if result.success:
                logger.info(f"Determinism verification PASSED: {result.edges_verified} edges verified in {result.verification_time_ms}ms")
            else:
                logger.error(f"Determinism verification FAILED: {result.to_dict()}")
            
            return result
            
        except Exception as e:
            result.error_details["exception"] = str(e)
            logger.exception(f"Determinism verification failed with exception: {e}")
            return result
    
    def _load_target_snapshot(
        self, 
        session: Any, 
        target_epoch: Optional[int]
    ) -> Optional[Tuple[TemporalEconState, int, str, str]]:
        """Load target snapshot for verification."""
        try:
            from sqlalchemy import text
            
            if target_epoch is not None:
                # Load specific epoch
                sql = text("""
                    SELECT state_json, epoch_id, snapshot_hash, snapshot_terminal_edge_hash
                    FROM economic_graph_state_snapshot 
                    WHERE epoch_id = :epoch_id
                """)
                result = session.execute(sql, {"epoch_id": target_epoch}).fetchone()
            else:
                # Load latest epoch
                sql = text("""
                    SELECT state_json, epoch_id, snapshot_hash, snapshot_terminal_edge_hash
                    FROM economic_graph_state_snapshot 
                    ORDER BY epoch_id DESC 
                    LIMIT 1
                """)
                result = session.execute(sql).fetchone()
            
            if result is None:
                return None
            
            state_json, epoch_id, snapshot_hash, terminal_edge_hash = result
            
            # Parse state from JSON
            state_data = json.loads(state_json)
            state = TemporalEconState.from_dict(state_data)
            
            return state, epoch_id, snapshot_hash, terminal_edge_hash
            
        except Exception as e:
            logger.error(f"Failed to load target snapshot: {e}")
            return None
    
    def _rebuild_state_from_scratch(
        self, 
        session: Any, 
        terminal_edge_hash: str
    ) -> TemporalEconState:
        """Rebuild state from scratch, bypassing all caches."""
        # Use the existing rebuild function but ensure we bypass hot state
        return _rebuild_protocol_state(session)
    
    def _compute_state_hash(self, state: TemporalEconState) -> str:
        """Compute deterministic hash of state for cryptographic provability."""
        state_dict = state.to_dict()
        state_json = _canonical_json_dumps(state_dict)
        
        # CRITICAL FIX: Include state commitment in hash, not just metadata
        # This prevents attackers from rewriting state_json while preserving metadata
        state_hash = hashlib.sha256(state_json.encode('utf-8')).hexdigest()
        
        # For cryptographic provability, the snapshot hash MUST include:
        # SHA256(state_hash + terminal_edge_hash + prev_snapshot_hash + epoch_id + protocol_version)
        # Minimum recommended: SHA256(canonical({state_hash, terminal_edge_hash, prev_snapshot_hash, epoch_id, protocol_version}))
        
        # For now, return the state hash (this should be combined with other fields in snapshot creation)
        return state_hash
    
    def _replay_edges_with_verification(
        self,
        session: Any,
        initial_state: TemporalEconState,
        snapshot_epoch: int,
        terminal_edge_hash: str,
        max_edges: Optional[int]
    ) -> Dict[str, Any]:
        """Replay edges with comprehensive integrity verification."""
        try:
            from sqlalchemy import text
            
            # Load edges that should be replayed from snapshot terminal sequence
            sql = text("""
                SELECT edge_hash, edge_json, transition_json, edge_sequence
                FROM economic_graph_edge_log 
                WHERE edge_sequence <= (
                    SELECT COALESCE(snapshot_terminal_edge_hash, 0)
                    FROM economic_graph_state_snapshot 
                    WHERE epoch_id = :epoch_id
                )
                ORDER BY edge_sequence ASC
            """)
            
            if max_edges is not None:
                sql = text(f"{sql} LIMIT :max_edges")
            
            result = session.execute(sql, {"epoch_id": snapshot_epoch, "max_edges": max_edges})
            
            # Replay with verification
            state = initial_state
            # CRITICAL FIX: For genesis replay, prev_hash must be None, not terminal_edge_hash
            prev_hash = None if snapshot_epoch == 0 else terminal_edge_hash
            edges_verified = 0
            edges_failed = 0
            merkle_violations = []
            transition_mismatches = []
            
            for row in result:
                stored_edge_hash, edge_json, transition_json, edge_sequence = row
                
                try:
                    # Parse edge and transition
                    edge_data = json.loads(edge_json)
                    stored_transition_data = json.loads(transition_json)
                    
                    # Recompute transition using engine
                    edge_obj = self.engine.reduce(state, edge_data)
                    recomputed_transition = self.engine.apply_edge(state, edge_obj)
                    
                    # Verify transition matches stored
                    recomputed_dict = recomputed_transition.to_dict()
                    if recomputed_dict != stored_transition_data:
                        transition_mismatches.append(f"Edge {edge_sequence}: transition mismatch")
                        edges_failed += 1
                        continue
                    
                    # Verify Merkle hash
                    computed_hash = self._compute_edge_hash(
                        edge_data, recomputed_dict, prev_hash
                    )
                    if computed_hash != stored_edge_hash:
                        merkle_violations.append(
                            f"Edge {edge_sequence}: hash mismatch "
                            f"computed={computed_hash[:8]}, stored={stored_edge_hash[:8]}"
                        )
                        edges_failed += 1
                        continue
                    
                    # Apply transition to state
                    state = recomputed_transition.state
                    prev_hash = stored_edge_hash
                    edges_verified += 1
                    
                except Exception as e:
                    logger.error(f"Failed to verify edge {edge_sequence}: {e}")
                    edges_failed += 1
                    continue
            
            return {
                "edges_verified": edges_verified,
                "edges_failed": edges_failed,
                "merkle_violations": merkle_violations,
                "transition_mismatches": transition_mismatches
            }
            
        except Exception as e:
            logger.error(f"Edge replay verification failed: {e}")
            return {
                "edges_verified": 0,
                "edges_failed": 0,
                "merkle_violations": [str(e)],
                "transition_mismatches": []
            }
    
    def _compute_edge_hash(
        self,
        edge: Dict[str, Any],
        transition: Dict[str, Any],
        prev_hash: Optional[str]
    ) -> str:
        """Compute edge hash with canonical serialization."""
        from musicchain.adapters.tia_rewards import _compute_merkleized_edge_hash
        return _compute_merkleized_edge_hash(edge, transition, prev_hash)


def verify_determinism(
    session: Any,
    target_epoch: Optional[int] = None,
    max_edges: Optional[int] = None
) -> DeterminismVerificationResult:
    """
    Convenience function for determinism verification.
    
    Args:
        session: Database session
        target_epoch: Specific epoch to verify, or None for latest
        max_edges: Maximum edges to verify, or None for all
        
    Returns:
        DeterminismVerificationResult with detailed analysis
    """
    verifier = DeterminismVerifier()
    return verifier.verify_deterministic_replay(session, target_epoch, max_edges)


def _replay_from_base_state(
        self,
        session: Any,
        base_state: TemporalEconState,
        edge_result: Any,
        max_edges: Optional[int]
    ) -> TemporalEconState:
        """
        Replay edges from base state to get correct terminal state.
        
        Args:
            session: Database session
            base_state: Clean base state to start replay from
            edge_result: Database query result
            max_edges: Maximum edges to replay
            
        Returns:
            Terminal state after replaying edges
        """
        try:
            state = base_state
            prev_hash = None  # Start with None for genesis
            
            edges_replayed = 0
            for row in edge_result:
                try:
                    stored_edge_hash, edge_json, transition_json, edge_sequence = row
                    
                    # Parse edge and transition
                    edge_data = json.loads(edge_json)
                    stored_transition_data = json.loads(transition_json)
                    
                    # Recompute transition using engine
                    edge_obj = self.engine.reduce(state, edge_data)
                    recomputed_transition = self.engine.apply_edge(state, edge_obj)
                    
                    # Verify transition matches stored
                    recomputed_dict = recomputed_transition.to_dict()
                    if recomputed_dict != stored_transition_data:
                        logger.warning(f"Transition mismatch at edge {edge_sequence} during base replay")
                        continue  # Skip but continue replay
                    
                    # Verify Merkle hash
                    computed_hash = self._compute_edge_hash(
                        edge_data, recomputed_dict, prev_hash
                    )
                    if computed_hash != stored_edge_hash:
                        logger.warning(f"Hash mismatch at edge {edge_sequence} during base replay")
                        continue  # Skip but continue replay
                    
                    # Apply transition to state
                    state = recomputed_transition.state
                    prev_hash = stored_edge_hash
                    edges_replayed += 1
                    
                    if max_edges and edges_replayed >= max_edges:
                        break
                        
                except Exception as e:
                    logger.error(f"Failed to replay edge {edge_sequence} during base replay: {e}")
                    continue
            
            logger.info(f"Base state replay completed: {edges_replayed} edges replayed")
            return state
            
        except Exception as e:
            logger.error(f"Base state replay failed: {e}")
            return base_state  # Return base state on failure


def run_determinism_test_suite(session: Any) -> Dict[str, Any]:
    """
    Run comprehensive determinism test suite.
    
    This tests:
    - Latest snapshot determinism
    - Multiple epoch verification
    - Partial replay verification
    - Edge limit testing
    
    Returns:
        Test suite results with pass/fail summary
    """
    logger.info("Starting determinism test suite...")
    
    test_results = {
        "latest_snapshot": None,
        "epoch_tests": {},
        "partial_replay": None,
        "edge_limits": {},
        "overall_success": False
    }
    
    try:
        # Test 1: Latest snapshot
        latest_result = verify_determinism(session)
        test_results["latest_snapshot"] = latest_result.to_dict()
        
        # Test 2: Multiple epochs (if available)
        try:
            from sqlalchemy import text
            sql = text("SELECT DISTINCT epoch_id FROM economic_graph_state_snapshot ORDER BY epoch_id DESC LIMIT 5")
            epochs = [row[0] for row in session.execute(sql).fetchall()]
            
            for epoch in epochs[1:]:  # Skip latest (already tested)
                epoch_result = verify_determinism(session, epoch)
                test_results["epoch_tests"][str(epoch)] = epoch_result.to_dict()
        except Exception as e:
            logger.warning(f"Epoch testing failed: {e}")
        
        # Test 3: Partial replay (limited edges)
        partial_result = verify_determinism(session, max_edges=100)
        test_results["partial_replay"] = partial_result.to_dict()
        
        # Test 4: Edge limits
        for limit in [10, 50, 100]:
            limit_result = verify_determinism(session, max_edges=limit)
            test_results["edge_limits"][str(limit)] = limit_result.to_dict()
        
        # Determine overall success
        all_results = [
            test_results["latest_snapshot"],
            *[test_results["epoch_tests"][k] for k in test_results["epoch_tests"]],
            test_results["partial_replay"],
            *[test_results["edge_limits"][k] for k in test_results["edge_limits"]]
        ]
        
        test_results["overall_success"] = all(r["success"] for r in all_results)
        
        logger.info(f"Determinism test suite completed: {'PASSED' if test_results['overall_success'] else 'FAILED'}")
        return test_results
        
    except Exception as e:
        logger.exception(f"Determinism test suite failed: {e}")
        test_results["error"] = str(e)
        return test_results
