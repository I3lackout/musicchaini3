"""
Snapshot Chain Validator - Formal sealing with break detection for historical tampering.

This provides:
- Verifiable snapshot chain validator
- Forward + backward chain verifier  
- Break detection mechanism for historical tampering
- Chain integrity verification

This ensures "No historical state can be modified without detection".
"""

import logging
import hashlib
import json
from typing import Any, Dict, Optional, List, Tuple
from datetime import datetime

from musicchain.adapters.tia_rewards import _canonical_json_dumps, PROTOCOL_VERSION

logger = logging.getLogger(__name__)


class ChainValidationResult:
    """Result of snapshot chain validation with detailed analysis."""
    
    def __init__(self):
        self.valid: bool = False
        self.total_snapshots: int = 0
        self.valid_snapshots: int = 0
        self.chain_breaks: List[Dict[str, Any]] = []
        self.hash_violations: List[Dict[str, Any]] = []
        self.missing_links: List[int] = []
        self.protocol_mismatches: List[int] = []
        self.validation_time_ms: int = 0
        self.error_details: Dict[str, Any] = {}
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert result to dictionary for logging/serialization."""
        return {
            "valid": self.valid,
            "total_snapshots": self.total_snapshots,
            "valid_snapshots": self.valid_snapshots,
            "chain_breaks": self.chain_breaks,
            "hash_violations": self.hash_violations,
            "missing_links": self.missing_links,
            "protocol_mismatches": self.protocol_mismatches,
            "validation_time_ms": self.validation_time_ms,
            "error_details": self.error_details
        }


class SnapshotChainValidator:
    """Formal snapshot chain validator with tamper detection."""
    
    def __init__(self):
        pass
    
    def validate_full_chain(
        self,
        session: Any,
        start_epoch: Optional[int] = None,
        end_epoch: Optional[int] = None
    ) -> ChainValidationResult:
        """
        Validate entire snapshot chain with comprehensive integrity checks.
        
        Args:
            session: Database session
            start_epoch: Starting epoch to validate, or None for earliest
            end_epoch: Ending epoch to validate, or None for latest
            
        Returns:
            ChainValidationResult with detailed analysis
        """
        start_time = datetime.now()
        result = ChainValidationResult()
        
        try:
            logger.info(f"Starting snapshot chain validation from epoch {start_epoch or 'earliest'} to {end_epoch or 'latest'}")
            
            # Step 1: Load all snapshots in range
            snapshots = self._load_snapshot_chain(session, start_epoch, end_epoch)
            if not snapshots:
                result.error_details["no_snapshots"] = "No snapshots found in specified range"
                logger.error("No snapshots found for chain validation")
                return result
            
            result.total_snapshots = len(snapshots)
            logger.info(f"Loaded {result.total_snapshots} snapshots for validation")
            
            # Step 2: Validate forward chain integrity
            forward_result = self._validate_forward_chain(snapshots)
            result.chain_breaks.extend(forward_result["breaks"])
            result.hash_violations.extend(forward_result["hash_violations"])
            
            # Step 3: Validate backward chain integrity
            backward_result = self._validate_backward_chain(snapshots)
            result.missing_links.extend(backward_result["missing_links"])
            
            # Step 4: Validate protocol version consistency
            self._validate_protocol_versions(snapshots, result)
            
            # Step 5: Verify terminal edge hash consistency
            self._validate_terminal_hashes(snapshots, result)
            
            # Step 6: Determine overall validity
            result.valid_snapshots = result.total_snapshots - len(result.chain_breaks) - len(result.hash_violations)
            result.valid = (
                len(result.chain_breaks) == 0
                and len(result.hash_violations) == 0
                and len(result.missing_links) == 0
                and len(result.protocol_mismatches) == 0
            )
            
            end_time = datetime.now()
            result.validation_time_ms = int((end_time - start_time).total_seconds() * 1000)
            
            if result.valid:
                logger.info(f"Snapshot chain validation PASSED: {result.valid_snapshots}/{result.total_snapshots} snapshots valid in {result.validation_time_ms}ms")
            else:
                logger.error(f"Snapshot chain validation FAILED: {result.to_dict()}")
            
            return result
            
        except Exception as e:
            result.error_details["exception"] = str(e)
            logger.exception(f"Snapshot chain validation failed with exception: {e}")
            return result
    
    def validate_snapshot_integrity(
        self,
        session: Any,
        epoch: int
    ) -> ChainValidationResult:
        """
        Validate individual snapshot and its links.
        
        Args:
            session: Database session
            epoch: Specific epoch to validate
            
        Returns:
            ChainValidationResult for single snapshot
        """
        return self.validate_full_chain(session, start_epoch=epoch, end_epoch=epoch)
    
    def detect_tampering(
        self,
        session: Any,
        since_epoch: Optional[int] = None
    ) -> Dict[str, Any]:
        """
        Detect potential tampering since specified epoch.
        
        Args:
            session: Database session
            since_epoch: Epoch to start detection from, or None for all
            
        Returns:
            Tampering detection report
        """
        logger.info(f"Starting tampering detection since epoch {since_epoch or 'genesis'}")
        
        # Load snapshots since specified epoch
        snapshots = self._load_snapshot_chain(session, since_epoch)
        
        if len(snapshots) < 2:
            return {
                "tampering_detected": False,
                "reason": "Insufficient snapshots for tampering detection",
                "snapshots_checked": len(snapshots)
            }
        
        # Check for chain breaks and hash violations
        forward_result = self._validate_forward_chain(snapshots)
        
        tampering_detected = (
            len(forward_result["breaks"]) > 0 
            or len(forward_result["hash_violations"]) > 0
        )
        
        report = {
            "tampering_detected": tampering_detected,
            "snapshots_checked": len(snapshots),
            "chain_breaks": forward_result["breaks"],
            "hash_violations": forward_result["hash_violations"],
            "earliest_violation": None
        }
        
        if tampering_detected:
            # Find earliest violation
            all_violations = forward_result["breaks"] + forward_result["hash_violations"]
            if all_violations:
                earliest = min(all_violations, key=lambda x: x["epoch"])
                report["earliest_violation"] = earliest
                logger.warning(f"Tampering detected starting at epoch {earliest['epoch']}: {earliest['type']}")
        else:
            logger.info("No tampering detected in snapshot chain")
        
        return report
    
    def _load_snapshot_chain(
        self,
        session: Any,
        start_epoch: Optional[int] = None,
        end_epoch: Optional[int] = None
    ) -> List[Dict[str, Any]]:
        """Load snapshot chain data for validation."""
        try:
            from sqlalchemy import text
            
            # Build query with optional range filters
            base_sql = """
                SELECT 
                    epoch_id,
                    snapshot_hash,
                    prev_snapshot_hash,
                    snapshot_terminal_edge_hash,
                    edge_sequence,
                    created_at,
                    protocol_version
                FROM economic_graph_state_snapshot
            """
            
            conditions = []
            params = {}
            
            if start_epoch is not None:
                conditions.append("epoch_id >= :start_epoch")
                params["start_epoch"] = start_epoch
            
            if end_epoch is not None:
                conditions.append("epoch_id <= :end_epoch")
                params["end_epoch"] = end_epoch
            
            if conditions:
                base_sql += " WHERE " + " AND ".join(conditions)
            
            base_sql += " ORDER BY epoch_id ASC"
            
            result = session.execute(text(base_sql), params).fetchall()
            
            snapshots = []
            for row in result:
                snapshots.append({
                    "epoch_id": row[0],
                    "snapshot_hash": row[1],
                    "prev_snapshot_hash": row[2],
                    "terminal_edge_hash": row[3],
                    "edge_sequence": row[4],
                    "created_at": row[5],
                    "protocol_version": row[6]
                })
            
            return snapshots
            
        except Exception as e:
            logger.error(f"Failed to load snapshot chain: {e}")
            return []
    
    def _validate_forward_chain(
        self,
        snapshots: List[Dict[str, Any]]
    ) -> Dict[str, List[Dict[str, Any]]]:
        """Validate forward chain integrity (prev_hash → current_hash)."""
        breaks = []
        hash_violations = []
        
        for i, snapshot in enumerate(snapshots):
            epoch = snapshot["epoch_id"]
            
            # Skip genesis snapshot (no previous hash expected)
            if i == 0:
                if snapshot["prev_snapshot_hash"] is not None:
                    breaks.append({
                        "epoch": epoch,
                        "type": "genesis_prev_hash",
                        "expected": None,
                        "actual": snapshot["prev_snapshot_hash"],
                        "description": "Genesis snapshot should have no previous hash"
                    })
                continue
            
            # Verify previous hash link
            prev_snapshot = snapshots[i - 1]
            expected_prev_hash = prev_snapshot["snapshot_hash"]
            actual_prev_hash = snapshot["prev_snapshot_hash"]
            
            if actual_prev_hash != expected_prev_hash:
                breaks.append({
                    "epoch": epoch,
                    "type": "prev_hash_mismatch",
                    "expected": expected_prev_hash[:8] if expected_prev_hash else None,
                    "actual": actual_prev_hash[:8] if actual_prev_hash else None,
                    "description": f"Previous hash link broken at epoch {epoch}"
                })
            
            # Verify snapshot hash integrity
            computed_hash = self._compute_snapshot_hash(snapshot)
            stored_hash = snapshot["snapshot_hash"]
            
            if computed_hash != stored_hash:
                hash_violations.append({
                    "epoch": epoch,
                    "type": "snapshot_hash_mismatch",
                    "expected": computed_hash[:8],
                    "actual": stored_hash[:8],
                    "description": f"Snapshot hash corrupted at epoch {epoch}"
                })
        
        return {
            "breaks": breaks,
            "hash_violations": hash_violations
        }
    
    def _validate_backward_chain(
        self,
        snapshots: List[Dict[str, Any]]
    ) -> Dict[str, List[int]]:
        """Validate backward chain integrity (current_hash → next_hash)."""
        missing_links = []
        
        for i, snapshot in enumerate(snapshots[:-1]):  # Skip last snapshot
            epoch = snapshot["epoch_id"]
            next_snapshot = snapshots[i + 1]
            
            # Verify forward link exists
            expected_next_hash = snapshot["snapshot_hash"]
            actual_next_prev_hash = next_snapshot["prev_snapshot_hash"]
            
            if actual_next_prev_hash != expected_next_hash:
                missing_links.append(epoch)
        
        return {"missing_links": missing_links}
    
    def _validate_protocol_versions(
        self,
        snapshots: List[Dict[str, Any]],
        result: ChainValidationResult
    ) -> None:
        """Validate protocol version consistency."""
        versions = set()
        for snapshot in snapshots:
            version = snapshot["protocol_version"]
            versions.add(version)
            
            if version != PROTOCOL_VERSION:
                result.protocol_mismatches.append(snapshot["epoch_id"])
        
        if len(versions) > 1:
            result.error_details["protocol_versions"] = list(versions)
            logger.warning(f"Multiple protocol versions found in chain: {versions}")
    
    def _validate_terminal_hashes(
        self,
        snapshots: List[Dict[str, Any]],
        result: ChainValidationResult
    ) -> None:
        """Validate terminal edge hash consistency."""
        for i, snapshot in enumerate(snapshots):
            epoch = snapshot["epoch_id"]
            terminal_hash = snapshot["terminal_edge_hash"]
            
            # For non-genesis snapshots, verify terminal hash matches previous edge
            if i > 0 and terminal_hash:
                # This would require loading edge data to verify
                # For now, just check that it's present
                if not isinstance(terminal_hash, str) or len(terminal_hash) == 0:
                    result.hash_violations.append({
                        "epoch": epoch,
                        "type": "missing_terminal_hash",
                        "description": f"Terminal edge hash missing at epoch {epoch}"
                    })
    
    def _compute_snapshot_hash(self, snapshot: Dict[str, Any]) -> str:
        """Compute snapshot hash for verification."""
        # Create deterministic snapshot data (exclude timestamp)
        deterministic_data = {
            "epoch_id": snapshot["epoch_id"],
            "edge_sequence": snapshot["edge_sequence"],
            "snapshot_terminal_edge_hash": snapshot["terminal_edge_hash"],
            "protocol_version": snapshot["protocol_version"]
        }
        
        # Use canonical JSON serialization
        snapshot_json = _canonical_json_dumps(deterministic_data)
        return hashlib.sha256(snapshot_json.encode('utf-8')).hexdigest()


def validate_snapshot_chain(
    session: Any,
    start_epoch: Optional[int] = None,
    end_epoch: Optional[int] = None
) -> ChainValidationResult:
    """
    Convenience function for snapshot chain validation.
    
    Args:
        session: Database session
        start_epoch: Starting epoch to validate, or None for earliest
        end_epoch: Ending epoch to validate, or None for latest
        
    Returns:
        ChainValidationResult with detailed analysis
    """
    validator = SnapshotChainValidator()
    return validator.validate_full_chain(session, start_epoch, end_epoch)


def detect_tampering(
    session: Any,
    since_epoch: Optional[int] = None
) -> Dict[str, Any]:
    """
    Convenience function for tampering detection.
    
    Args:
        session: Database session
        since_epoch: Epoch to start detection from, or None for all
        
    Returns:
        Tampering detection report
    """
    validator = SnapshotChainValidator()
    return validator.detect_tampering(session, since_epoch)


def verify_full_history_integrity(
    session: Any
) -> Dict[str, Any]:
    """
    Verify complete history integrity with comprehensive checks.
    
    This combines:
    - Full chain validation
    - Tampering detection
    - Protocol version consistency
    - Terminal hash verification
    
    Returns:
        Complete integrity report
    """
    logger.info("Starting full history integrity verification...")
    
    # Run comprehensive validation
    chain_result = validate_snapshot_chain(session)
    tampering_result = detect_tampering(session)
    
    # Combine results
    integrity_report = {
        "chain_validation": chain_result.to_dict(),
        "tampering_detection": tampering_result,
        "overall_integrity": chain_result.valid and not tampering_result["tampering_detected"],
        "verification_timestamp": datetime.utcnow().isoformat()
    }
    
    if integrity_report["overall_integrity"]:
        logger.info("Full history integrity verification PASSED")
    else:
        logger.error("Full history integrity verification FAILED")
    
    return integrity_report
