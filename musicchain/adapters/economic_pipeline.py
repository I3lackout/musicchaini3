"""
Economic Execution Pipeline - Single abstraction for complete economic flow.

This formalizes the scattered logic into a unified pipeline:
Edge Ingest → Reduce (pure) → Validate (quarantine rules) → Persist (ECVM log + sequence) → Apply (authoritative balances) → Commit snapshot (optional epoch) → Update hot state cache

Target flow:
1. Edge Ingest: Parse and validate incoming edge data
2. Reduce: Pure computation of economic transition
3. Validate: Apply quarantine rules and invariants
4. Persist: Atomic ECVM log with sequence allocation
5. Apply: Authoritative balance updates to SQLAlchemy models
6. Commit: Optional snapshot creation for epoch boundaries
7. Update: Hot state cache invalidation

This provides:
- Single entrypoint for all economic operations
- Consistent error handling and rollback
- Atomic transaction boundaries
- Comprehensive logging and telemetry
- Deterministic execution guarantees
"""

import logging
from typing import Any, Dict, Optional, Tuple, Union
from datetime import datetime
from decimal import Decimal
from enum import Enum

from musicchain.graph.economic_graph_models import (
    EconomicMode,
    EdgeType,
    NodeType,
    TemporalEconEdge,
    TemporalEconState,
    StateTransition
)
from musicchain.adapters.tia_rewards import (
    get_economic_engine,
    persist_ecvm_edge_transition,
    _apply_rewards_authoritative,
    invalidate_hot_state,
    PROTOCOL_VERSION,
    get_computed_edge_count
)

logger = logging.getLogger(__name__)


class PipelineStage(Enum):
    """Pipeline execution stages for tracking and debugging."""
    INGEST = "edge_ingest"
    REDUCE = "transition_reduce"
    VALIDATE = "transition_validate"
    PERSIST = "edge_persist"
    APPLY = "balance_apply"
    COMMIT = "snapshot_commit"
    UPDATE = "cache_update"


class PipelineResult:
    """Result of economic pipeline execution with detailed stage tracking."""
    
    def __init__(self):
        self.success: bool = False
        self.stage: Optional[PipelineStage] = None
        self.error: Optional[str] = None
        self.edge_sequence: Optional[int] = None
        self.transition: Optional[StateTransition] = None
        self.rewards_applied: Dict[str, Decimal] = {}
        self.snapshot_created: bool = False
        self.cache_invalidated: bool = False
        self.execution_time_ms: int = 0
        self.stage_results: Dict[str, Any] = {}
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert result to dictionary for logging/serialization."""
        return {
            "success": self.success,
            "stage": self.stage.value if self.stage else None,
            "error": self.error,
            "edge_sequence": self.edge_sequence,
            "transition_applied": self.transition is not None,
            "rewards_applied": self.rewards_applied,
            "snapshot_created": self.snapshot_created,
            "cache_invalidated": self.cache_invalidated,
            "execution_time_ms": self.execution_time_ms,
            "stage_results": self.stage_results
        }


class EconomicPipeline:
    """Unified economic execution pipeline with deterministic guarantees."""
    
    def __init__(self):
        self.engine = get_economic_engine()
    
    def execute_edge(
        self,
        session: Any,
        *,
        action_type: str,
        listener: Any,
        creator: Any,
        play_seconds: float,
        action_time: Optional[Any] = None,
        force_snapshot: bool = False,
        validate_only: bool = False
    ) -> PipelineResult:
        """
        Execute complete economic pipeline for edge processing.
        
        Args:
            session: Database session
            action_type: Type of economic interaction
            listener: User performing action
            creator: User receiving action
            play_seconds: Duration of interaction
            action_time: When action occurred
            force_snapshot: Force snapshot creation after execution
            validate_only: Only validate, don't persist or apply
            
        Returns:
            PipelineResult with detailed execution tracking
        """
        start_time = datetime.now()
        result = PipelineResult()
        
        try:
            logger.info(f"Starting economic pipeline: {action_type} by user:{listener.id} → user:{creator.id}")
            
            # Stage 1: Edge Ingest
            result.stage = PipelineStage.INGEST
            edge_data = self._ingest_edge(action_type, listener, creator, play_seconds, action_time)
            result.stage_results["edge_ingested"] = {
                "action_type": action_type,
                "source": edge_data["source"],
                "target": edge_data["target"],
                "play_seconds": play_seconds
            }
            
            # Stage 2: Reduce (pure computation)
            result.stage = PipelineStage.REDUCE
            transition = self._reduce_transition(edge_data)
            result.transition = transition
            result.stage_results["transition_reduced"] = {
                "delta": transition.delta,
                "violations": transition.meta.get("violations", []),
                "quarantined": transition.meta.get("quarantined", False)
            }
            
            # Stage 3: Validate (quarantine rules)
            result.stage = PipelineStage.VALIDATE
            validation_result = self._validate_transition(transition)
            result.stage_results["transition_validated"] = validation_result
            
            if validation_result["blocked"]:
                result.success = False
                result.error = f"Transition blocked by quarantine: {validation_result['violations']}"
                logger.warning(f"Economic pipeline blocked at validation stage: {result.error}")
                return result
            
            if validate_only:
                result.success = True
                logger.info(f"Economic pipeline validation completed (validate_only mode)")
                return result
            
            # Stage 4: Persist (ECVM log + sequence)
            result.stage = PipelineStage.PERSIST
            persist_result = self._persist_edge(session, edge_data, transition)
            result.edge_sequence = persist_result["sequence"]
            result.stage_results["edge_persisted"] = persist_result
            
            if not persist_result["success"]:
                result.success = False
                result.error = f"Edge persistence failed: {persist_result['error']}"
                logger.error(f"Economic pipeline failed at persist stage: {result.error}")
                return result
            
            # Stage 5: Apply (authoritative balances)
            result.stage = PipelineStage.APPLY
            apply_result = self._apply_balances(session, transition, listener, creator)
            result.rewards_applied = apply_result["rewards"]
            result.stage_results["balances_applied"] = apply_result
            
            if not apply_result["success"]:
                result.success = False
                result.error = f"Balance application failed: {apply_result['error']}"
                logger.error(f"Economic pipeline failed at apply stage: {result.error}")
                return result
            
            # Stage 6: Commit (optional snapshot)
            result.stage = PipelineStage.COMMIT
            commit_result = self._commit_snapshot(session, force_snapshot)
            result.snapshot_created = commit_result["created"]
            result.stage_results["snapshot_committed"] = commit_result
            
            # Stage 7: Update (cache invalidation)
            result.stage = PipelineStage.UPDATE
            self._update_cache()
            result.cache_invalidated = True
            result.stage_results["cache_updated"] = {"invalidated": True}
            
            # Final success
            result.success = True
            result.stage = None  # Clear stage on success
            
            end_time = datetime.now()
            result.execution_time_ms = int((end_time - start_time).total_seconds() * 1000)
            
            logger.info(f"Economic pipeline COMPLETED: sequence {result.edge_sequence}, {result.execution_time_ms}ms")
            return result
            
        except Exception as e:
            result.success = False
            result.error = str(e)
            result.stage = result.stage  # Keep stage where error occurred
            logger.exception(f"Economic pipeline failed at stage {result.stage}: {e}")
            return result
    
    def _ingest_edge(
        self,
        action_type: str,
        listener: Any,
        creator: Any,
        play_seconds: float,
        action_time: Optional[Any]
    ) -> Dict[str, Any]:
        """Stage 1: Parse and validate incoming edge data."""
        try:
            from musicchain.adapters.tia_rewards import _ACTION_TO_EDGE
            
            edge_type = _ACTION_TO_EDGE.get(action_type)
            if edge_type is None:
                raise ValueError(f"Unknown action_type: {action_type}")
            
            source_id = f"user:{listener.id}"
            target_id = f"user:{creator.id}"
            
            edge = TemporalEconEdge(
                source=source_id,
                target=target_id,
                event_type=edge_type,
                category="track_interactions",
                mode=EconomicMode.TRIAD,
                count=1,
                context={
                    "play_seconds": play_seconds,
                    "action_time": str(action_time) if action_time else None
                },
            )
            
            return edge.to_dict()
            
        except Exception as e:
            logger.error(f"Edge ingestion failed: {e}")
            raise
    
    def _reduce_transition(
        self,
        edge_data: Dict[str, Any]
    ) -> StateTransition:
        """Stage 2: Pure computation of economic transition."""
        try:
            edge = TemporalEconEdge.from_dict(edge_data)
            transition = self.engine.reduce(self.engine.create_empty_state(), edge)
            return transition
            
        except Exception as e:
            logger.error(f"Transition reduction failed: {e}")
            raise
    
    def _validate_transition(
        self,
        transition: StateTransition
    ) -> Dict[str, Any]:
        """Stage 3: Apply quarantine rules and invariants."""
        try:
            violations = transition.meta.get("violations", [])
            quarantined = transition.meta.get("quarantined", False)
            
            validation_result = {
                "violations": violations,
                "quarantined": quarantined,
                "blocked": quarantined and len(violations) > 0,
                "warnings": []
            }
            
            # Add additional validation warnings if needed
            if not transition.delta:
                validation_result["warnings"].append("Empty transition delta")
            
            return validation_result
            
        except Exception as e:
            logger.error(f"Transition validation failed: {e}")
            raise
    
    def _persist_edge(
        self,
        session: Any,
        edge_data: Dict[str, Any],
        transition: StateTransition
    ) -> Dict[str, Any]:
        """Stage 4: Atomic ECVM log with sequence allocation."""
        try:
            edge_sequence = persist_ecvm_edge_transition(
                session,
                edge=edge_data,
                transition=transition.to_dict()
            )
            
            if edge_sequence is None:
                return {
                    "success": False,
                    "sequence": None,
                    "error": "Failed to persist edge transition"
                }
            
            return {
                "success": True,
                "sequence": edge_sequence,
                "edge_hash": transition.meta.get("edge_hash"),
                "error": None
            }
            
        except Exception as e:
            logger.error(f"Edge persistence failed: {e}")
            return {
                "success": False,
                "sequence": None,
                "error": str(e)
            }
    
    def _apply_balances(
        self,
        session: Any,
        transition: StateTransition,
        listener: Any,
        creator: Any
    ) -> Dict[str, Any]:
        """Stage 5: Authoritative balance updates to SQLAlchemy models."""
        try:
            delta = transition.delta
            
            # Convert delta to reward format
            rewards = {
                "listener": self._to_decimal_dict(delta.get("activist", {})),
                "creator": self._to_decimal_dict(delta.get("creator", {})),
                "chain": self._to_decimal_dict(delta.get("chain", {})),
            }
            
            # Apply rewards authoritatively
            _apply_rewards_authoritative(session, rewards, listener, creator)
            
            return {
                "success": True,
                "rewards": rewards,
                "error": None
            }
            
        except Exception as e:
            logger.error(f"Balance application failed: {e}")
            return {
                "success": False,
                "rewards": {},
                "error": str(e)
            }
    
    def _commit_snapshot(
        self,
        session: Any,
        force_snapshot: bool
    ) -> Dict[str, Any]:
        """Stage 6: Optional snapshot creation for epoch boundaries."""
        try:
            # Determine if snapshot should be created
            should_create = force_snapshot or self._should_create_snapshot(session)
            
            if not should_create:
                return {
                    "created": False,
                    "reason": "No snapshot needed"
                }
            
            # Atomic epoch close (snapshot + proofs + system root + QC + seal)
            from musicchain.adapters.epoch_finalization import close_epoch
            from musicchain.adapters.tia_rewards import get_hot_state

            state = get_hot_state(session)
            close_result = close_epoch(session, state)
            
            return {
                "created": close_result.get("success", False),
                "reason": "Epoch close" if close_result.get("success") else close_result.get("error", "failed"),
                "epoch_id": close_result.get("epoch_id"),
                "system_root": close_result.get("system_root"),
            }
            
        except Exception as e:
            logger.error(f"Snapshot creation failed: {e}")
            return {
                "created": False,
                "reason": str(e)
            }
    
    def _update_cache(self) -> None:
        """Stage 7: Hot state cache invalidation."""
        try:
            invalidate_hot_state()
            logger.debug("Hot state cache invalidated")
            
        except Exception as e:
            logger.error(f"Cache update failed: {e}")
    
    def _should_create_snapshot(self, session: Any) -> bool:
        """Determine if snapshot should be created based on edge count."""
        try:
            current_edge_count = get_computed_edge_count(session)
            
            # Create snapshot every 1000 edges or on force
            return current_edge_count % 1000 == 0
            
        except Exception as e:
            logger.error(f"Snapshot decision failed: {e}")
            return False
    
    def _to_decimal_dict(self, obj: Dict[str, Any]) -> Dict[str, Decimal]:
        """Convert dictionary values to Decimal type."""
        return {k: Decimal(str(v)) if v is not None else Decimal("0") for k, v in obj.items()}


# Global pipeline instance
_pipeline_instance: Optional[EconomicPipeline] = None


def get_economic_pipeline() -> EconomicPipeline:
    """Get cached pipeline instance or create new one."""
    global _pipeline_instance
    if _pipeline_instance is None:
        _pipeline_instance = EconomicPipeline()
    return _pipeline_instance


def execute_economic_edge(
    session: Any,
    *,
    action_type: str,
    listener: Any,
    creator: Any,
    play_seconds: float,
    action_time: Optional[Any] = None,
    force_snapshot: bool = False,
    validate_only: bool = False
) -> PipelineResult:
    """
    Convenience function for economic pipeline execution.
    
    Args:
        session: Database session
        action_type: Type of economic interaction
        listener: User performing action
        creator: User receiving action
        play_seconds: Duration of interaction
        action_time: When action occurred
        force_snapshot: Force snapshot creation after execution
        validate_only: Only validate, don't persist or apply
        
    Returns:
        PipelineResult with detailed execution tracking
    """
    pipeline = get_economic_pipeline()
    return pipeline.execute_edge(
        session,
        action_type=action_type,
        listener=listener,
        creator=creator,
        play_seconds=play_seconds,
        action_time=action_time,
        force_snapshot=force_snapshot,
        validate_only=validate_only
    )


def validate_economic_edge(
    session: Any,
    *,
    action_type: str,
    listener: Any,
    creator: Any,
    play_seconds: float,
    action_time: Optional[Any] = None
) -> PipelineResult:
    """
    Validate economic edge without persisting or applying.
    
    Args:
        session: Database session
        action_type: Type of economic interaction
        listener: User performing action
        creator: User receiving action
        play_seconds: Duration of interaction
        action_time: When action occurred
        
    Returns:
        PipelineResult with validation results only
    """
    return execute_economic_edge(
        session,
        action_type=action_type,
        listener=listener,
        creator=creator,
        play_seconds=play_seconds,
        action_time=action_time,
        validate_only=True
    )
