"""
State Transition Proofs - Pre_state_hash + edge_hash + post_state_hash commitments.

This provides cryptographic provability for each state transition by committing to:
- pre_state_hash: Hash of state before transition
- edge_hash: Hash of the economic edge
- post_state_hash: Hash of state after transition
- transition_hash: Combined hash of the complete transition

This ensures state corruption cannot evade localized detection and enables
partial replay proofs with cryptographic guarantees.
"""

import logging
import json
import hashlib
import copy
from typing import Any, Dict, List, Optional, Tuple
from datetime import datetime
from dataclasses import dataclass, asdict

from musicchain.graph.economic_graph_models import TemporalEconState
from musicchain.adapters.tia_rewards import _canonical_json_dumps
from musicchain.adapters.hash_domains import (
    STATE_DOMAIN,
    EDGE_DOMAIN,
    TRANSITION_DOMAIN,
    domain_hash,
)
from musicchain.adapters.delta_transitions import (
    DeltaTransitionRecord,
    build_delta_record,
    apply_delta_record,
    replay_state_with_deltas,
    deltas_match,
    delta_record_hash,
    delta_record_from_dict,
)
from musicchain.adapters.snapshot_checkpoints import SnapshotCheckpointEngine
from musicchain.adapters.economic_state_merkle import (
    EconomicStateMerkleTree,
    CachedStateMerkle,
    compute_state_merkle_root,
    transition_chain_root,
    system_root_commitment,
)
from musicchain.adapters.economic_vm_persistence import (
    persist_transition_proof,
    load_transition_proof,
    persist_economic_checkpoint,
    persist_chain_accumulator_step,
    load_running_chain_root,
    load_latest_chain_accumulator,
)
from musicchain.adapters.incremental_transition_chain import (
    GENESIS_CHAIN_ROOT,
    CHAIN_ALGORITHM_INCREMENTAL,
    CHAIN_ALGORITHM_MERKLE,
    append_transition_to_chain_root,
    compute_segment_chain_root,
    genesis_root_for_start,
)

logger = logging.getLogger(__name__)


def _parse_proof_ts(raw: Any) -> datetime:
    if isinstance(raw, datetime):
        return raw
    if isinstance(raw, str):
        try:
            return datetime.fromisoformat(raw.replace("Z", "+00:00")).replace(tzinfo=None)
        except ValueError:
            pass
    return datetime.utcnow()


@dataclass
class StateTransitionProof:
    """Cryptographic proof of a state transition."""
    edge_sequence: int
    pre_state_hash: str
    post_state_hash: str
    edge_hash: str
    transition_hash: str
    transition_data: Dict[str, Any]
    proof_timestamp: datetime
    verification_metadata: Dict[str, Any]
    delta_record: Optional[Dict[str, Any]] = None
    post_state_merkle_root: Optional[str] = None


@dataclass
class TransitionVerificationResult:
    """Result of transition proof verification."""
    edge_sequence: int
    proof_valid: bool
    hash_verifications: Dict[str, bool]
    transition_consistency: bool
    verification_details: Dict[str, Any]
    verification_timestamp: datetime
    pre_state_hash: str = ""
    post_state_hash: str = ""


class StateTransitionProofEngine:
    """
    Engine for creating and verifying state transition proofs.
    
    This engine provides cryptographic proofs for each state transition,
    ensuring that state corruption cannot evade detection and enabling
    partial replay proofs with full cryptographic guarantees.
    """
    
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """
        Initialize state transition proof engine.
        
        Args:
            config: Configuration for proof engine
        """
        self.config = config or {}
        self.transition_proofs: Dict[int, StateTransitionProof] = {}
        self.delta_records: Dict[int, DeltaTransitionRecord] = {}
        
        # Configuration
        self.hash_algorithm = self.config.get("hash_algorithm", "SHA256")
        self.include_transition_data = self.config.get("include_transition_data", True)
        self.store_delta_transitions = self.config.get("store_delta_transitions", True)
        self.compression_enabled = self.config.get("compression", {}).get("enabled", False)

        # Canonical-input → domain hash caches (replay hot path)
        self._state_hash_cache: Dict[str, str] = {}
        self._edge_hash_cache: Dict[str, str] = {}
        self._transition_hash_cache: Dict[str, str] = {}

        # Checkpoint integration (Phase 10)
        checkpoint_cfg = dict(self.config.get("checkpoints", {}))
        self.checkpoints_enabled = bool(checkpoint_cfg.pop("enabled", True))
        self.latest_sequence = 0
        self.checkpoint_engine: Optional[SnapshotCheckpointEngine] = None
        if self.checkpoints_enabled:
            checkpoint_cfg.setdefault("state_hash_fn", self._compute_state_hash_from_dict)
            self.checkpoint_engine = SnapshotCheckpointEngine(checkpoint_cfg)

        # Merkle state roots (Phase 11)
        merkle_cfg = self.config.get("merkle", {})
        self.merkle_enabled = bool(merkle_cfg.get("enabled", True))
        self.merkle_tree: Optional[CachedStateMerkle] = None

        persistence_cfg = self.config.get("persistence", {})
        self.persist_proofs = bool(persistence_cfg.get("enabled", True))
        self.persist_auto_commit = bool(persistence_cfg.get("auto_commit", True))
        self._db_session = persistence_cfg.get("session")

        chain_cfg = self.config.get("chain_root", {})
        self.chain_root_algorithm = chain_cfg.get("algorithm", CHAIN_ALGORITHM_INCREMENTAL)
        self.running_chain_root: str = GENESIS_CHAIN_ROOT
        self.last_chain_sequence: int = 0
        if self._db_session is not None:
            self._hydrate_chain_accumulator()
    
    def create_transition_proof(
        self,
        edge_sequence: int,
        pre_state: TemporalEconState,
        post_state: TemporalEconState,
        edge_data: Dict[str, Any],
        transition_data: Dict[str, Any]
    ) -> StateTransitionProof:
        """
        Create cryptographic proof for a state transition.
        
        Args:
            edge_sequence: Edge sequence number
            pre_state: State before transition
            post_state: State after transition
            edge_data: Economic edge data
            transition_data: Transition data
            
        Returns:
            State transition proof
        """
        try:
            logger.info(f"Creating transition proof for edge {edge_sequence}")
            
            # Compute state hashes
            pre_state_hash = self._compute_state_hash(pre_state)
            post_state_hash = self._compute_state_hash(post_state)

            # Compute edge hash
            edge_hash = self._compute_edge_hash(edge_data, transition_data)

            delta_rec: Optional[DeltaTransitionRecord] = None
            if self.store_delta_transitions:
                delta_rec = build_delta_record(
                    edge_sequence=edge_sequence,
                    pre_state=pre_state,
                    post_state=post_state,
                    edge_hash=edge_hash,
                    metadata={"edge_sequence": edge_sequence},
                )
                self.delta_records[edge_sequence] = delta_rec

            post_merkle_root = self._update_merkle_tree(pre_state, post_state, delta_rec)

            transition_hash = self._compute_transition_hash(
                pre_state_hash,
                edge_hash,
                post_state_hash,
                transition_data,
                delta_rec,
            )

            stored_transition_data = transition_data
            stored_delta_dict: Optional[Dict[str, Any]] = None
            if self.store_delta_transitions and delta_rec is not None:
                stored_delta_dict = delta_rec.to_dict()
                if not self.include_transition_data:
                    stored_transition_data = {
                        "format": "delta_v1",
                        "delta_hash": delta_record_hash(delta_rec),
                        "edge_sequence": edge_sequence,
                    }
            
            # Create proof
            proof = StateTransitionProof(
                edge_sequence=edge_sequence,
                pre_state_hash=pre_state_hash,
                post_state_hash=post_state_hash,
                edge_hash=edge_hash,
                transition_hash=transition_hash,
                transition_data=stored_transition_data,
                proof_timestamp=datetime.utcnow(),
                verification_metadata={
                    "hash_algorithm": self.hash_algorithm,
                    "state_commitment": True,
                    "edge_commitment": True,
                    "transition_commitment": True,
                    "delta_storage": self.store_delta_transitions,
                    "merkle_enabled": self.merkle_enabled,
                    "post_state_merkle_root": post_merkle_root,
                },
                delta_record=stored_delta_dict,
                post_state_merkle_root=post_merkle_root,
            )
            
            # Store proof
            self.transition_proofs[edge_sequence] = proof
            self.latest_sequence = max(self.latest_sequence, edge_sequence)

            if self.checkpoint_engine and self.checkpoint_engine.should_create_checkpoint(
                edge_sequence
            ):
                self._maybe_create_checkpoint(edge_sequence, post_state)
            
            if self.persist_proofs:
                self._persist_transition_proof_record(
                    proof, auto_commit=self.persist_auto_commit
                )

            self._append_incremental_chain_root(edge_sequence, transition_hash)
            
            logger.info(f"Created transition proof for edge {edge_sequence}: {transition_hash[:8]}")
            
            return proof
            
        except Exception as e:
            logger.error(f"Failed to create transition proof: {e}")
            raise
    
    def verify_transition_proof(
        self,
        edge_sequence: int,
        pre_state: TemporalEconState,
        post_state: TemporalEconState,
        edge_data: Dict[str, Any],
        transition_data: Dict[str, Any]
    ) -> TransitionVerificationResult:
        """
        Verify a state transition proof.
        
        Args:
            edge_sequence: Edge sequence number
            pre_state: State before transition
            post_state: State after transition
            edge_data: Economic edge data
            transition_data: Transition data
            
        Returns:
            Transition verification result
        """
        try:
            logger.info(f"Verifying transition proof for edge {edge_sequence}")
            
            # Get stored proof (memory → DB)
            stored_proof = self._get_stored_proof(edge_sequence)
            if not stored_proof:
                return TransitionVerificationResult(
                    edge_sequence=edge_sequence,
                    proof_valid=False,
                    hash_verifications={},
                    transition_consistency=False,
                    verification_details={"error": "No stored proof found"},
                    verification_timestamp=datetime.utcnow()
                )
            
            # Compute current hashes
            current_pre_state_hash = self._compute_state_hash(pre_state)
            current_post_state_hash = self._compute_state_hash(post_state)
            current_edge_hash = self._compute_edge_hash(edge_data, transition_data)
            current_transition_hash = self._compute_transition_hash(
                current_pre_state_hash,
                current_edge_hash,
                current_post_state_hash,
                transition_data,
                self._delta_record_for_verify(stored_proof, pre_state, post_state),
            )
            
            # Verify individual hashes
            hash_verifications = {
                "pre_state_hash": current_pre_state_hash == stored_proof.pre_state_hash,
                "post_state_hash": current_post_state_hash == stored_proof.post_state_hash,
                "edge_hash": current_edge_hash == stored_proof.edge_hash,
                "transition_hash": current_transition_hash == stored_proof.transition_hash
            }
            
            # Verify transition consistency
            transition_consistent = all(hash_verifications.values())
            
            # Check transition data / delta consistency
            transition_data_consistent = True
            delta_consistent = True
            if stored_proof.delta_record:
                computed_delta = build_delta_record(
                    edge_sequence=edge_sequence,
                    pre_state=pre_state,
                    post_state=post_state,
                    edge_hash=stored_proof.edge_hash,
                )
                stored_delta = delta_record_from_dict(stored_proof.delta_record)
                delta_consistent = (
                    deltas_match(computed_delta.account_deltas, stored_delta.account_deltas)
                    and computed_delta.global_supply_deltas == stored_delta.global_supply_deltas
                )
                replayed = apply_delta_record(
                    copy.deepcopy(pre_state),
                    stored_delta,
                    in_place=True,
                )
                delta_replay_hash_match = (
                    self._compute_state_hash(replayed) == current_post_state_hash
                )
                delta_consistent = delta_consistent and delta_replay_hash_match
            elif self.include_transition_data and stored_proof.transition_data:
                current_transition_json = _canonical_json_dumps(transition_data)
                stored_transition_json = _canonical_json_dumps(stored_proof.transition_data)
                transition_data_consistent = current_transition_json == stored_transition_json

            merkle_consistent = True
            if self.merkle_enabled and stored_proof.post_state_merkle_root:
                computed_merkle = compute_state_merkle_root(post_state)
                merkle_consistent = computed_merkle == stored_proof.post_state_merkle_root
            
            # Overall proof validity
            proof_valid = (
                transition_consistent
                and transition_data_consistent
                and delta_consistent
                and merkle_consistent
            )
            
            verification_details = {
                "stored_proof_hash": stored_proof.transition_hash,
                "computed_proof_hash": current_transition_hash,
                "hash_matches": current_transition_hash == stored_proof.transition_hash,
                "transition_data_consistent": transition_data_consistent,
                "delta_consistent": delta_consistent,
                "merkle_consistent": merkle_consistent,
                "verification_metadata": stored_proof.verification_metadata,
                "pre_state_hash": stored_proof.pre_state_hash,
                "post_state_hash": stored_proof.post_state_hash,
            }
            
            return TransitionVerificationResult(
                edge_sequence=edge_sequence,
                proof_valid=proof_valid,
                hash_verifications=hash_verifications,
                transition_consistency=transition_consistent,
                verification_details=verification_details,
                verification_timestamp=datetime.utcnow(),
                pre_state_hash=stored_proof.pre_state_hash,
                post_state_hash=stored_proof.post_state_hash,
            )
            
        except Exception as e:
            logger.error(f"Failed to verify transition proof: {e}")
            return TransitionVerificationResult(
                edge_sequence=edge_sequence,
                proof_valid=False,
                hash_verifications={},
                transition_consistency=False,
                verification_details={"error": str(e)},
                verification_timestamp=datetime.utcnow()
            )
    
    def verify_transition_chain(
        self,
        start_sequence: int,
        end_sequence: int,
        states: List[TemporalEconState],
        edges: List[Dict[str, Any]],
        transitions: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """
        Verify a chain of state transitions.
        
        Args:
            start_sequence: Starting edge sequence
            end_sequence: Ending edge sequence
            states: List of states (should be len(edges) + 1)
            edges: List of edge data
            transitions: List of transition data
            
        Returns:
            Chain verification results
        """
        try:
            logger.info(f"Verifying transition chain from {start_sequence} to {end_sequence}")
            
            if len(states) != len(edges) + 1:
                return {
                    "success": False,
                    "error": f"State count mismatch: {len(states)} states vs {len(edges)} edges"
                }
            
            if len(transitions) != len(edges):
                return {
                    "success": False,
                    "error": f"Transition count mismatch: {len(transitions)} transitions vs {len(edges)} edges"
                }
            
            chain_results = []
            total_verified = 0
            total_failed = 0
            
            for i in range(len(edges)):
                edge_sequence = start_sequence + i
                pre_state = states[i]
                post_state = states[i + 1]
                edge_data = edges[i]
                transition_data = transitions[i]
                
                # Verify individual transition
                verification_result = self.verify_transition_proof(
                    edge_sequence, pre_state, post_state, edge_data, transition_data
                )
                
                chain_results.append(asdict(verification_result))
                
                if verification_result.proof_valid:
                    total_verified += 1
                else:
                    total_failed += 1
            
            # Check chain continuity
            chain_continuous = self._verify_chain_continuity(chain_results)
            
            # Calculate overall success
            overall_success = total_failed == 0 and chain_continuous
            
            return {
                "success": overall_success,
                "start_sequence": start_sequence,
                "end_sequence": end_sequence,
                "total_transitions": len(edges),
                "total_verified": total_verified,
                "total_failed": total_failed,
                "chain_continuous": chain_continuous,
                "individual_results": chain_results,
                "verification_timestamp": datetime.utcnow().isoformat()
            }
            
        except Exception as e:
            logger.error(f"Failed to verify transition chain: {e}")
            return {
                "success": False,
                "error": str(e),
                "start_sequence": start_sequence,
                "end_sequence": end_sequence
            }
    
    def create_partial_replay_proof(
        self,
        replay_start_sequence: int,
        replay_end_sequence: int,
        initial_state: TemporalEconState,
        final_state: TemporalEconState,
        replayed_proofs: List[StateTransitionProof]
    ) -> Dict[str, Any]:
        """
        Create proof for partial replay verification.
        
        Args:
            replay_start_sequence: Starting edge sequence for replay
            replay_end_sequence: Ending edge sequence for replay
            initial_state: State before replay
            final_state: State after replay
            replayed_proofs: Proofs from replayed transitions
            
        Returns:
            Partial replay proof
        """
        try:
            logger.info(f"Creating partial replay proof for sequences {replay_start_sequence}-{replay_end_sequence}")
            
            # Compute initial and final state hashes
            initial_state_hash = self._compute_state_hash(initial_state)
            final_state_hash = self._compute_state_hash(final_state)
            
            # Verify replayed proofs form a valid chain
            chain_valid = self._verify_replayed_chain(replayed_proofs)
            
            # Check that the first proof's pre_state_hash matches initial state
            first_proof_matches = True
            if replayed_proofs:
                first_proof_matches = replayed_proofs[0].pre_state_hash == initial_state_hash
            
            # Check that the last proof's post_state_hash matches final state
            last_proof_matches = True
            if replayed_proofs:
                last_proof_matches = replayed_proofs[-1].post_state_hash == final_state_hash
            
            # Compute replay hash commitment
            replay_commitment = self._compute_replay_commitment(
                replay_start_sequence, replay_end_sequence, replayed_proofs
            )
            
            # Overall replay validity
            replay_valid = chain_valid and first_proof_matches and last_proof_matches
            
            return {
                "replay_valid": replay_valid,
                "replay_start_sequence": replay_start_sequence,
                "replay_end_sequence": replay_end_sequence,
                "initial_state_hash": initial_state_hash,
                "final_state_hash": final_state_hash,
                "replayed_transitions": len(replayed_proofs),
                "chain_valid": chain_valid,
                "first_proof_matches": first_proof_matches,
                "last_proof_matches": last_proof_matches,
                "replay_commitment": replay_commitment,
                "proof_timestamp": datetime.utcnow().isoformat()
            }
            
        except Exception as e:
            logger.error(f"Failed to create partial replay proof: {e}")
            return {
                "success": False,
                "error": str(e),
                "replay_start_sequence": replay_start_sequence,
                "replay_end_sequence": replay_end_sequence
            }
    
    def clear_hash_caches(self) -> None:
        """Drop memoized domain hashes (e.g. after long replay batches)."""
        self._state_hash_cache.clear()
        self._edge_hash_cache.clear()
        self._transition_hash_cache.clear()

    @staticmethod
    def _cache_key(canonical_json: str) -> str:
        return hashlib.sha256(canonical_json.encode("utf-8")).hexdigest()

    def _cached_domain_hash(
        self,
        cache: Dict[str, str],
        domain: bytes,
        canonical_json: str,
    ) -> str:
        key = self._cache_key(canonical_json)
        hit = cache.get(key)
        if hit is not None:
            return hit
        digest = domain_hash(domain, canonical_json.encode("utf-8"))
        cache[key] = digest
        return digest

    def _compute_state_hash(self, state: TemporalEconState) -> str:
        """
        Compute deterministic hash of state.
        
        Args:
            state: State to hash
            
        Returns:
            State hash
        """
        try:
            state_dict = state.to_dict()
            state_json = _canonical_json_dumps(state_dict)
            return self._cached_domain_hash(
                self._state_hash_cache, STATE_DOMAIN, state_json
            )
            
        except Exception as e:
            logger.error(f"Failed to compute state hash: {e}")
            raise
    
    def _compute_edge_hash(self, edge_data: Dict[str, Any], transition_data: Dict[str, Any]) -> str:
        """
        Compute deterministic hash of edge.
        
        Args:
            edge_data: Edge data
            transition_data: Transition data
            
        Returns:
            Edge hash
        """
        try:
            edge_dict = {
                "edge": edge_data,
                "transition": transition_data
            }
            edge_json = _canonical_json_dumps(edge_dict)
            return self._cached_domain_hash(
                self._edge_hash_cache, EDGE_DOMAIN, edge_json
            )
            
        except Exception as e:
            logger.error(f"Failed to compute edge hash: {e}")
            raise
    
    def _delta_record_for_verify(
        self,
        stored_proof: StateTransitionProof,
        pre_state: TemporalEconState,
        post_state: TemporalEconState,
    ) -> Optional[DeltaTransitionRecord]:
        if stored_proof.delta_record:
            return delta_record_from_dict(stored_proof.delta_record)
        if self.store_delta_transitions:
            return build_delta_record(
                edge_sequence=stored_proof.edge_sequence,
                pre_state=pre_state,
                post_state=post_state,
                edge_hash=stored_proof.edge_hash,
            )
        return None

    def replay_state_from_deltas(
        self,
        initial_state: TemporalEconState,
        start_sequence: int,
        end_sequence: int,
    ) -> TemporalEconState:
        """Replay delta records from initial checkpoint state."""
        records = self._collect_delta_records(start_sequence, end_sequence)
        return replay_state_with_deltas(initial_state, records)

    def replay_from_checkpoint(self, end_sequence: int) -> Dict[str, Any]:
        """
        Replay state to end_sequence from the nearest checkpoint + delta chain.

        O(k) where k = transitions since last checkpoint instead of full history.
        """
        if not self.checkpoint_engine:
            return {
                "success": False,
                "error": "Checkpoints not enabled",
                "end_sequence": end_sequence,
            }

        try:
            checkpoint_seq = self.checkpoint_engine.get_nearest_checkpoint_sequence(
                end_sequence
            )
            if checkpoint_seq is None:
                return {
                    "success": False,
                    "error": "No checkpoint available for replay",
                    "end_sequence": end_sequence,
                }

            checkpoint = self.checkpoint_engine.get_nearest_checkpoint(end_sequence)
            if checkpoint is None:
                return {
                    "success": False,
                    "error": f"Failed to load checkpoint at sequence {checkpoint_seq}",
                    "end_sequence": end_sequence,
                }

            state_dict = self.checkpoint_engine.load_checkpoint_state(checkpoint_seq)
            if not state_dict:
                return {
                    "success": False,
                    "error": f"Checkpoint state missing at sequence {checkpoint_seq}",
                    "end_sequence": end_sequence,
                }

            base_state = TemporalEconState.from_dict(state_dict)
            base_hash = self._compute_state_hash(base_state)
            checkpoint_valid = base_hash == checkpoint.state_hash
            if not checkpoint_valid:
                return {
                    "success": False,
                    "error": "Checkpoint state_hash mismatch",
                    "checkpoint_sequence": checkpoint_seq,
                    "expected_hash": checkpoint.state_hash,
                    "computed_hash": base_hash,
                    "end_sequence": end_sequence,
                }

            delta_start = checkpoint_seq + 1
            if delta_start > end_sequence:
                final_state = base_state
                deltas_applied = 0
            else:
                missing = [
                    seq
                    for seq in range(delta_start, end_sequence + 1)
                    if seq not in self.delta_records
                ]
                if missing:
                    return {
                        "success": False,
                        "error": "Missing delta records for replay range",
                        "missing_sequences": missing[:10],
                        "checkpoint_sequence": checkpoint_seq,
                        "end_sequence": end_sequence,
                    }
                final_state = self.replay_state_from_deltas(
                    base_state, delta_start, end_sequence
                )
                deltas_applied = end_sequence - delta_start + 1

            final_hash = self._compute_state_hash(final_state)
            stored_proof = self.transition_proofs.get(end_sequence)
            proof_hash_match = (
                stored_proof is not None and stored_proof.post_state_hash == final_hash
            )

            return {
                "success": True,
                "checkpoint_sequence": checkpoint_seq,
                "delta_start_sequence": delta_start if delta_start <= end_sequence else None,
                "end_sequence": end_sequence,
                "deltas_applied": deltas_applied,
                "checkpoint_valid": checkpoint_valid,
                "final_state_hash": final_hash,
                "proof_hash_match": proof_hash_match,
                "state": final_state,
            }

        except Exception as e:
            logger.error(f"Failed replay from checkpoint: {e}")
            return {
                "success": False,
                "error": str(e),
                "end_sequence": end_sequence,
            }

    def compute_transition_chain_root(
        self,
        start_sequence: int,
        end_sequence: int,
        *,
        algorithm: Optional[str] = None,
    ) -> str:
        """Chain root over transition hashes in [start_sequence, end_sequence]."""
        algo = algorithm or self.chain_root_algorithm
        if algo == CHAIN_ALGORITHM_MERKLE:
            hashes = [
                self.transition_proofs[seq].transition_hash
                for seq in range(start_sequence, end_sequence + 1)
                if seq in self.transition_proofs
            ]
            return transition_chain_root(hashes)
        return self._compute_incremental_chain_root(start_sequence, end_sequence)

    def _compute_incremental_chain_root(
        self,
        start_sequence: int,
        end_sequence: int,
    ) -> str:
        if end_sequence < start_sequence:
            return self.running_chain_root or GENESIS_CHAIN_ROOT

        if start_sequence <= 1 and self._db_session is not None:
            stored_end = load_running_chain_root(self._db_session, end_sequence)
            if stored_end:
                return stored_end

        prev_boundary: Optional[str] = None
        if start_sequence > 1 and self._db_session is not None:
            prev_boundary = load_running_chain_root(self._db_session, start_sequence - 1)

        start_root = genesis_root_for_start(start_sequence, prev_boundary)
        hash_map = {
            seq: self.transition_proofs[seq].transition_hash
            for seq in range(start_sequence, end_sequence + 1)
            if seq in self.transition_proofs
        }
        if not hash_map and self._db_session is not None:
            from musicchain.adapters.economic_vm_persistence import load_transition_proofs_range

            for row in load_transition_proofs_range(
                self._db_session, start_sequence, end_sequence
            ):
                hash_map[row.edge_sequence] = row.transition_hash

        return compute_segment_chain_root(
            start_root, start_sequence, end_sequence, hash_map
        )

    def _hydrate_chain_accumulator(self) -> None:
        if self._db_session is None:
            return
        latest = load_latest_chain_accumulator(self._db_session)
        if latest:
            self.running_chain_root = latest["running_chain_root"]
            self.last_chain_sequence = latest["edge_sequence"]

    def _get_prev_chain_root(self, sequence: int) -> str:
        if sequence <= 1:
            return GENESIS_CHAIN_ROOT
        if sequence - 1 == self.last_chain_sequence:
            return self.running_chain_root
        if self._db_session is not None:
            stored = load_running_chain_root(self._db_session, sequence - 1)
            if stored:
                return stored
        return self._compute_incremental_chain_root(1, sequence - 1)

    def _append_incremental_chain_root(
        self,
        edge_sequence: int,
        transition_hash: str,
    ) -> str:
        prev_root = self._get_prev_chain_root(edge_sequence)
        new_root = append_transition_to_chain_root(
            prev_root, transition_hash, edge_sequence
        )
        self.running_chain_root = new_root
        self.last_chain_sequence = edge_sequence
        if self._db_session is not None:
            try:
                persist_chain_accumulator_step(
                    self._db_session,
                    edge_sequence,
                    transition_hash,
                    new_root,
                    chain_algorithm=CHAIN_ALGORITHM_INCREMENTAL,
                    auto_commit=self.persist_auto_commit,
                )
            except Exception as exc:
                logger.error(
                    "Failed to persist chain accumulator at %s: %s",
                    edge_sequence,
                    exc,
                )
        return new_root

    def compute_system_root_commitment(
        self,
        snapshot_root: str,
        epoch_id: int,
        start_sequence: int,
        end_sequence: int,
    ) -> Dict[str, Any]:
        """
        Bind snapshot sealing root to fine-grained transition chain root.

        Returns commitment hash plus component roots for audit trails.
        """
        chain_root = self.compute_transition_chain_root(start_sequence, end_sequence)
        commitment = system_root_commitment(
            snapshot_root=snapshot_root,
            transition_chain_root_hash=chain_root,
            epoch_id=epoch_id,
            start_sequence=start_sequence,
            end_sequence=end_sequence,
        )
        return {
            "system_root": commitment,
            "snapshot_root": snapshot_root,
            "transition_chain_root": chain_root,
            "chain_root_algorithm": self.chain_root_algorithm,
            "epoch_id": epoch_id,
            "start_sequence": start_sequence,
            "end_sequence": end_sequence,
        }

    def get_state_merkle_root(self, state: Optional[TemporalEconState] = None) -> Optional[str]:
        if not self.merkle_enabled:
            return None
        if state is not None:
            return compute_state_merkle_root(state)
        if self.merkle_tree is not None:
            return self.merkle_tree.merkle_root
        return None

    def _update_merkle_tree(
        self,
        pre_state: TemporalEconState,
        post_state: TemporalEconState,
        delta_rec: Optional[DeltaTransitionRecord],
    ) -> Optional[str]:
        if not self.merkle_enabled:
            return None
        if self.merkle_tree is None:
            self.merkle_tree = CachedStateMerkle.from_state(pre_state)
        if delta_rec is not None:
            return self.merkle_tree.apply_delta(delta_rec, post_state)
        self.merkle_tree = CachedStateMerkle.from_state(post_state)
        return self.merkle_tree.merkle_root

    def set_db_session(self, session: Any) -> None:
        self._db_session = session
        self._hydrate_chain_accumulator()

    def _persist_transition_proof_record(
        self, proof: StateTransitionProof, *, auto_commit: bool = True
    ) -> None:
        if self._db_session is None:
            return
        try:
            persist_transition_proof(
                self._db_session,
                {
                    "edge_sequence": proof.edge_sequence,
                    "pre_state_hash": proof.pre_state_hash,
                    "post_state_hash": proof.post_state_hash,
                    "edge_hash": proof.edge_hash,
                    "transition_hash": proof.transition_hash,
                    "merkle_root": proof.post_state_merkle_root or "",
                    "proof_data": {
                        "transition_data": proof.transition_data,
                        "delta_record": proof.delta_record,
                        "verification_metadata": proof.verification_metadata,
                        "proof_timestamp": proof.proof_timestamp.isoformat(),
                    },
                },
                auto_commit=auto_commit,
            )
        except Exception as e:
            logger.error("Failed to persist transition proof %s: %s", proof.edge_sequence, e)

    def _proof_from_persisted(self, row: Any) -> StateTransitionProof:
        from musicchain.adapters.economic_vm_persistence import PersistedTransitionProof

        if not isinstance(row, PersistedTransitionProof):
            raise TypeError("expected PersistedTransitionProof")
        data = row.proof_data
        return StateTransitionProof(
            edge_sequence=row.edge_sequence,
            pre_state_hash=row.pre_state_hash,
            post_state_hash=row.post_state_hash,
            edge_hash=row.edge_hash,
            transition_hash=row.transition_hash,
            transition_data=data.get("transition_data", {}),
            proof_timestamp=_parse_proof_ts(data.get("proof_timestamp")),
            verification_metadata=data.get("verification_metadata", {}),
            delta_record=data.get("delta_record"),
            post_state_merkle_root=row.merkle_root or data.get("post_state_merkle_root"),
        )

    def _get_stored_proof(self, edge_sequence: int) -> Optional[StateTransitionProof]:
        proof = self.transition_proofs.get(edge_sequence)
        if proof is not None:
            return proof
        if self._db_session is None:
            return None
        try:
            persisted = load_transition_proof(self._db_session, edge_sequence)
            if persisted is None:
                return None
            proof = self._proof_from_persisted(persisted)
            self.transition_proofs[edge_sequence] = proof
            if proof.delta_record:
                self.delta_records[edge_sequence] = delta_record_from_dict(proof.delta_record)
            return proof
        except Exception as e:
            logger.error("Failed to load proof %s from DB: %s", edge_sequence, e)
            return None

    def verify_replay_from_checkpoint(
        self,
        end_sequence: int,
        expected_state: TemporalEconState,
    ) -> Dict[str, Any]:
        """Verify checkpoint+delta replay reaches expected_state hash."""
        replay = self.replay_from_checkpoint(end_sequence)
        if not replay.get("success"):
            return replay

        expected_hash = self._compute_state_hash(expected_state)
        final_hash = replay["final_state_hash"]
        hash_match = final_hash == expected_hash

        return {
            **replay,
            "verified": hash_match,
            "expected_state_hash": expected_hash,
            "hash_match": hash_match,
        }

    def _maybe_create_checkpoint(
        self,
        sequence_number: int,
        state: TemporalEconState,
    ) -> None:
        if not self.checkpoint_engine:
            return
        state_hash = self._compute_state_hash(state)
        merkle_root = self.get_state_merkle_root(state)
        chain_root = ""
        system_root = ""
        if self.latest_sequence >= sequence_number:
            chain_root = self.compute_transition_chain_root(1, sequence_number)
        self.checkpoint_engine.create_checkpoint(
            sequence_number=sequence_number,
            state_hash=state_hash,
            state_data=state.to_dict(),
            merkle_root=merkle_root,
        )
        if self._db_session is not None:
            try:
                persist_economic_checkpoint(
                    self._db_session,
                    {
                        "sequence_number": sequence_number,
                        "checkpoint_hash": state_hash,
                        "state_hash": state_hash,
                        "merkle_root": merkle_root or "",
                        "chain_root": chain_root,
                        "system_root": system_root,
                        "state_data": state.to_dict(),
                    },
                    auto_commit=self.persist_auto_commit,
                )
            except Exception as e:
                logger.error("Failed to persist checkpoint %s to DB: %s", sequence_number, e)

    def _compute_state_hash_from_dict(self, state_data: Dict[str, Any]) -> str:
        state = TemporalEconState.from_dict(state_data)
        return self._compute_state_hash(state)

    def _collect_delta_records(
        self,
        start_sequence: int,
        end_sequence: int,
    ) -> List[DeltaTransitionRecord]:
        return [
            self.delta_records[seq]
            for seq in range(start_sequence, end_sequence + 1)
            if seq in self.delta_records
        ]

    def get_delta_record(self, edge_sequence: int) -> Optional[DeltaTransitionRecord]:
        return self.delta_records.get(edge_sequence)

    def _compute_transition_hash(
        self,
        pre_state_hash: str,
        edge_hash: str,
        post_state_hash: str,
        transition_data: Dict[str, Any],
        delta_record: Optional[DeltaTransitionRecord] = None,
    ) -> str:
        """
        Compute deterministic hash of complete transition.
        
        Args:
            pre_state_hash: Hash of pre-state
            edge_hash: Hash of edge
            post_state_hash: Hash of post-state
            transition_data: Transition data
            
        Returns:
            Transition hash
        """
        try:
            if delta_record is not None:
                transition_dict = {
                    "pre_state_hash": pre_state_hash,
                    "edge_hash": edge_hash,
                    "post_state_hash": post_state_hash,
                    "delta_record": delta_record.to_dict(),
                    "hash_algorithm": self.hash_algorithm,
                    "proof_version": "2.0-delta",
                }
            else:
                transition_dict = {
                    "pre_state_hash": pre_state_hash,
                    "edge_hash": edge_hash,
                    "post_state_hash": post_state_hash,
                    "transition_data": transition_data,
                    "hash_algorithm": self.hash_algorithm,
                    "proof_version": "1.0",
                }
            transition_json = _canonical_json_dumps(transition_dict)
            return self._cached_domain_hash(
                self._transition_hash_cache, TRANSITION_DOMAIN, transition_json
            )
            
        except Exception as e:
            logger.error(f"Failed to compute transition hash: {e}")
            raise
    
    def _verify_chain_continuity(self, chain_results: List[Dict[str, Any]]) -> bool:
        """
        CRITICAL FIX: Verify that transition chain is continuous with Hpost(n)=Hpre(n+1).
        
        This enforces the fundamental cryptographic property:
        H_post^(n) = H_pre^(n+1) for all transitions n
        
        Args:
            chain_results: Results from individual transition verifications
            
        Returns:
            True if chain is continuous and cryptographically sound
        """
        try:
            for i, result in enumerate(chain_results):
                if not result["proof_valid"]:
                    logger.error(f"Chain continuity failed: invalid proof at position {i}")
                    return False
                
                # CRITICAL FIX: Enforce Hpost(n)=Hpre(n+1) continuity
                if i < len(chain_results) - 1:
                    current_result = result
                    next_result = chain_results[i + 1]
                    
                    current_post_hash = current_result.get("post_state_hash")
                    next_pre_hash = next_result.get("pre_state_hash")
                    if not current_post_hash:
                        current_post_hash = current_result.get("verification_details", {}).get(
                            "post_state_hash"
                        )
                    if not next_pre_hash:
                        next_pre_hash = next_result.get("verification_details", {}).get(
                            "pre_state_hash"
                        )

                    if not current_post_hash or not next_pre_hash:
                        logger.error(
                            f"Chain continuity failed at transition {i}: "
                            "missing post_state_hash or pre_state_hash in proof result"
                        )
                        return False

                    # CRITICAL VERIFICATION: Hpost(n) must equal Hpre(n+1)
                    if current_post_hash != next_pre_hash:
                        logger.error(
                            f"Chain continuity violation at transition {i}: "
                            f"Hpost({i})={current_post_hash[:8] if current_post_hash else 'None'} != "
                            f"Hpre({i+1})={next_pre_hash[:8] if next_pre_hash else 'None'}"
                        )
                        return False
                    
                    logger.debug(f"Chain continuity verified: Hpost({i}) = Hpre({i+1}) = {current_post_hash[:8] if current_post_hash else 'None'}")
            
            logger.info(f"Chain continuity verified for {len(chain_results)} transitions")
            return True
            
        except Exception as e:
            logger.error(f"Failed to verify chain continuity: {e}")
            return False
    
    def _verify_replayed_chain(self, replayed_proofs: List[StateTransitionProof]) -> bool:
        """
        Verify that replayed proofs form a valid chain.
        
        Args:
            replayed_proofs: List of replayed transition proofs
            
        Returns:
            True if chain is valid
        """
        try:
            if not replayed_proofs:
                return True
            
            # Sort proofs by edge sequence
            sorted_proofs = sorted(replayed_proofs, key=lambda p: p.edge_sequence)
            
            # Verify sequence continuity
            for i in range(len(sorted_proofs) - 1):
                current_proof = sorted_proofs[i]
                next_proof = sorted_proofs[i + 1]
                
                # Check that post_state_hash matches next pre_state_hash
                if current_proof.post_state_hash != next_proof.pre_state_hash:
                    logger.warning(f"Chain break at sequence {current_proof.edge_sequence}")
                    return False
                
                # Check sequence continuity
                if next_proof.edge_sequence != current_proof.edge_sequence + 1:
                    logger.warning(f"Sequence gap: {current_proof.edge_sequence} -> {next_proof.edge_sequence}")
                    return False
            
            return True
            
        except Exception as e:
            logger.error(f"Failed to verify replayed chain: {e}")
            return False
    
    def _compute_replay_commitment(
        self,
        start_sequence: int,
        end_sequence: int,
        replayed_proofs: List[StateTransitionProof]
    ) -> str:
        """
        Compute commitment for replay verification.
        
        Args:
            start_sequence: Starting sequence
            end_sequence: Ending sequence
            replayed_proofs: List of replayed proofs
            
        Returns:
            Replay commitment hash
        """
        try:
            commitment_data = {
                "start_sequence": start_sequence,
                "end_sequence": end_sequence,
                "transition_hashes": [p.transition_hash for p in replayed_proofs],
                "commitment_version": "1.0"
            }
            commitment_json = _canonical_json_dumps(commitment_data)
            return hashlib.sha256(commitment_json.encode('utf-8')).hexdigest()
            
        except Exception as e:
            logger.error(f"Failed to compute replay commitment: {e}")
            raise
    
    def get_proof_statistics(self) -> Dict[str, Any]:
        """
        Get statistics about stored transition proofs.
        
        Returns:
            Proof statistics
        """
        try:
            total_proofs = len(self.transition_proofs)
            
            if total_proofs == 0:
                return {
                    "total_proofs": 0,
                    "proof_statistics": {}
                }
            
            # Calculate sequence range
            sequences = list(self.transition_proofs.keys())
            min_sequence = min(sequences)
            max_sequence = max(sequences)
            
            # Calculate hash distribution
            hash_prefixes = {}
            for proof in self.transition_proofs.values():
                prefix = proof.transition_hash[:4]
                hash_prefixes[prefix] = hash_prefixes.get(prefix, 0) + 1
            
            return {
                "total_proofs": total_proofs,
                "sequence_range": {
                    "min": min_sequence,
                    "max": max_sequence,
                    "span": max_sequence - min_sequence + 1
                },
                "hash_distribution": hash_prefixes,
                "proof_metadata": {
                    "hash_algorithm": self.hash_algorithm,
                    "include_transition_data": self.include_transition_data,
                    "compression_enabled": self.compression_enabled,
                    "checkpoints_enabled": self.checkpoints_enabled,
                    "merkle_enabled": self.merkle_enabled,
                    "latest_sequence": self.latest_sequence,
                    "merkle_root": self.get_state_merkle_root(),
                },
                "checkpoint_statistics": (
                    self.checkpoint_engine.get_checkpoint_statistics()
                    if self.checkpoint_engine
                    else {}
                ),
                "statistics_timestamp": datetime.utcnow().isoformat()
            }
            
        except Exception as e:
            logger.error(f"Failed to get proof statistics: {e}")
            return {
                "success": False,
                "error": str(e)
            }


def create_state_transition_proof(
    edge_sequence: int,
    pre_state: TemporalEconState,
    post_state: TemporalEconState,
    edge_data: Dict[str, Any],
    transition_data: Dict[str, Any],
    config: Optional[Dict[str, Any]] = None
) -> StateTransitionProof:
    """
    Convenience function for creating state transition proofs.
    
    Args:
        edge_sequence: Edge sequence number
        pre_state: State before transition
        post_state: State after transition
        edge_data: Economic edge data
        transition_data: Transition data
        config: Configuration for proof engine
        
    Returns:
        State transition proof
    """
    engine = StateTransitionProofEngine(config)
    return engine.create_transition_proof(edge_sequence, pre_state, post_state, edge_data, transition_data)


def verify_state_transition_proof(
    edge_sequence: int,
    pre_state: TemporalEconState,
    post_state: TemporalEconState,
    edge_data: Dict[str, Any],
    transition_data: Dict[str, Any],
    config: Optional[Dict[str, Any]] = None
) -> TransitionVerificationResult:
    """
    Convenience function for verifying state transition proofs.
    
    Args:
        edge_sequence: Edge sequence number
        pre_state: State before transition
        post_state: State after transition
        edge_data: Economic edge data
        transition_data: Transition data
        config: Configuration for proof engine
        
    Returns:
        Transition verification result
    """
    engine = StateTransitionProofEngine(config)
    return engine.verify_transition_proof(edge_sequence, pre_state, post_state, edge_data, transition_data)
