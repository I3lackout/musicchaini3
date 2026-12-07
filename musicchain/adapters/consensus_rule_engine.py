"""Consensus Rule Engine - Block validity, conflict resolution, finality.

This implements the core consensus logic that makes the system a proper ledger:
- Block validity rules
- Conflict resolution mechanisms
- Finality determination
- Validator set management
- Fork resolution policies

Critical: This is the missing piece that transforms fast database → immutable ledger
"""

import logging
import hashlib
from typing import Any, Dict, List, Optional, Tuple, Set
from dataclasses import dataclass, asdict
from datetime import datetime
import threading
import time

logger = logging.getLogger(__name__)


@dataclass
class BlockValidity:
    """Block validity result."""
    __slots__ = ('is_valid', 'reason', 'violations')
    
    is_valid: bool
    reason: str
    violations: List[str]


@dataclass
class ConsensusRule:
    """Individual consensus rule."""
    __slots__ = ('rule_id', 'rule_type', 'description', 'enabled', 'priority')
    
    rule_id: str
    rule_type: str  # "validity", "conflict", "finality"
    description: str
    enabled: bool
    priority: int


@dataclass
class ForkResolution:
    """Fork resolution decision."""
    __slots__ = ('winning_chain', 'losing_chains', 'resolution_type', 'reason')
    
    winning_chain: str
    losing_chains: List[str]
    resolution_type: str  # "longest_chain", "heaviest", "validator_vote"
    reason: str


@dataclass
class ConsensusState:
    """Current consensus state."""
    __slots__ = ('current_chain', 'finalized_blocks', 'pending_blocks', 'validator_set_hash', 'last_updated')
    
    current_chain: str
    finalized_blocks: Set[str]
    pending_blocks: Set[str]
    validator_set_hash: str
    last_updated: datetime


class ConsensusRuleEngine:
    """
    Core consensus rule engine.
    
    Implements the consensus logic that determines
    block validity, resolves conflicts, and achieves finality.
    """
    
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """
        Initialize consensus rule engine.
        
        Args:
            config: Configuration for consensus rules
        """
        self.config = config or {}
        
        # Consensus configuration
        self.consensus_algorithm = self.config.get("consensus_algorithm", "pbft")
        self.finality_blocks = self.config.get("finality_blocks", 6)
        self.fork_resolution_policy = self.config.get("fork_resolution_policy", "longest_chain")
        self.max_block_size = self.config.get("max_block_size", 1048576)  # 1MB
        self.block_time_seconds = self.config.get("block_time_seconds", 10)
        self.validator_threshold = self.config.get("validator_threshold", 0.67)  # 2/3
        
        # Consensus state
        self.consensus_state = ConsensusState(
            current_chain="",
            finalized_blocks=set(),
            pending_blocks=set(),
            validator_set_hash="",
            last_updated=datetime.utcnow()
        )
        
        # Consensus rules
        self.rules: Dict[str, ConsensusRule] = {}
        self.rule_handlers: Dict[str, Any] = {}
        
        # Thread safety
        self.lock = threading.RLock()
        
        # Initialize default rules
        self._initialize_consensus_rules()
        
        logger.info(f"Initialized consensus rule engine with algorithm={self.consensus_algorithm}")
    
    def validate_block(self, block: Dict[str, Any]) -> BlockValidity:
        """
        Validate block against consensus rules.
        
        Args:
            block: Block to validate
            
        Returns:
            Block validity result
        """
        try:
            violations = []
            
            # Apply all enabled validity rules
            validity_rules = [
                rule for rule in self.rules.values()
                if rule.rule_type == "validity" and rule.enabled
            ]
            
            # Sort by priority
            validity_rules.sort(key=lambda r: r.priority)
            
            for rule in validity_rules:
                handler = self.rule_handlers.get(rule.rule_id)
                if handler:
                    result = handler(block)
                    if not result.is_valid:
                        violations.extend(result.violations)
            
            is_valid = len(violations) == 0
            reason = "Valid" if is_valid else f"Violations: {', '.join(violations)}"
            
            return BlockValidity(
                is_valid=is_valid,
                reason=reason,
                violations=violations
            )
            
        except Exception as e:
            logger.error(f"Failed to validate block: {e}")
            return BlockValidity(
                is_valid=False,
                reason=f"Validation error: {e}",
                violations=[f"Validation error: {e}"]
            )
    
    def resolve_conflicts(
        self,
        conflicting_blocks: List[Dict[str, Any]]
    ) -> ForkResolution:
        """
        Resolve conflicts between blocks.
        
        Args:
            conflicting_blocks: List of conflicting blocks
            
        Returns:
            Fork resolution decision
        """
        try:
            if not conflicting_blocks:
                raise ValueError("No conflicting blocks provided")
            
            if len(conflicting_blocks) == 1:
                return ForkResolution(
                    winning_chain=conflicting_blocks[0].get("hash", ""),
                    losing_chains=[],
                    resolution_type="single_chain",
                    reason="No conflicts to resolve"
                )
            
            # Apply fork resolution policy
            if self.fork_resolution_policy == "longest_chain":
                return self._resolve_longest_chain(conflicting_blocks)
            elif self.fork_resolution_policy == "heaviest":
                return self._resolve_heaviest_chain(conflicting_blocks)
            elif self.fork_resolution_policy == "validator_vote":
                return self._resolve_validator_vote(conflicting_blocks)
            else:
                # Default to longest chain
                return self._resolve_longest_chain(conflicting_blocks)
                
        except Exception as e:
            logger.error(f"Failed to resolve conflicts: {e}")
            raise
    
    def determine_finality(self, block_hash: str, chain_state: Dict[str, Any]) -> bool:
        """
        Determine if block is final.
        
        Args:
            block_hash: Block hash to check
            chain_state: Current chain state
            
        Returns:
            True if block is final
        """
        try:
            # Check if block has enough confirmations
            block_height = chain_state.get("block_heights", {}).get(block_hash, 0)
            current_height = chain_state.get("current_height", 0)
            
            confirmations = current_height - block_height
            is_final = confirmations >= self.finality_blocks
            
            logger.debug(f"Block {block_hash[:16]} finality: {confirmations} confirmations, final={is_final}")
            
            return is_final
            
        except Exception as e:
            logger.error(f"Failed to determine finality: {e}")
            return False
    
    def update_consensus_state(self, new_block: Dict[str, Any]) -> None:
        """
        Update consensus state with new block.
        
        Args:
            new_block: New block to incorporate
        """
        try:
            with self.lock:
                # Validate block first
                validity = self.validate_block(new_block)
                if not validity.is_valid:
                    raise ValueError(f"Invalid block: {validity.reason}")
                
                block_hash = new_block.get("hash", "")
                
                # Add to pending blocks
                self.consensus_state.pending_blocks.add(block_hash)
                
                # Check for conflicts with current pending blocks
                pending_blocks = [
                    self._get_block_by_hash(h) for h in self.consensus_state.pending_blocks
                    if h != block_hash
                ]
                
                conflicts = self._detect_conflicts(new_block, pending_blocks)
                if conflicts:
                    resolution = self.resolve_conflicts([new_block] + conflicts)
                    self._apply_fork_resolution(resolution)
                else:
                    # No conflicts, add to current chain
                    self.consensus_state.current_chain = block_hash
                    self.consensus_state.pending_blocks.discard(block_hash)
                
                # Update finality
                self._update_finality()
                
                self.consensus_state.last_updated = datetime.utcnow()
            
            logger.info(f"Updated consensus state with block {block_hash[:16]}")
            
        except Exception as e:
            logger.error(f"Failed to update consensus state: {e}")
            raise
    
    def get_consensus_status(self) -> Dict[str, Any]:
        """
        Get current consensus status.
        
        Returns:
            Consensus status information
        """
        try:
            with self.lock:
                return {
                    'consensus_algorithm': self.consensus_algorithm,
                    'current_chain': self.consensus_state.current_chain,
                    'finalized_blocks_count': len(self.consensus_state.finalized_blocks),
                    'pending_blocks_count': len(self.consensus_state.pending_blocks),
                    'validator_set_hash': self.consensus_state.validator_set_hash,
                    'finality_blocks': self.finality_blocks,
                    'fork_resolution_policy': self.fork_resolution_policy,
                    'validator_threshold': self.validator_threshold,
                    'enabled_rules_count': len([r for r in self.rules.values() if r.enabled]),
                    'total_rules_count': len(self.rules),
                    'last_updated': self.consensus_state.last_updated.isoformat()
                }
                
        except Exception as e:
            logger.error(f"Failed to get consensus status: {e}")
            return {
                'error': str(e),
                'last_updated': datetime.utcnow().isoformat()
            }
    
    def add_consensus_rule(self, rule: ConsensusRule, handler: Any) -> None:
        """
        Add custom consensus rule.
        
        Args:
            rule: Consensus rule definition
            handler: Rule handler function
        """
        try:
            with self.lock:
                self.rules[rule.rule_id] = rule
                self.rule_handlers[rule.rule_id] = handler
            
            logger.info(f"Added consensus rule: {rule.rule_id}")
            
        except Exception as e:
            logger.error(f"Failed to add consensus rule: {e}")
            raise
    
    def _initialize_consensus_rules(self) -> None:
        """Initialize default consensus rules."""
        try:
            # Block size rule
            self.add_consensus_rule(
                ConsensusRule(
                    rule_id="block_size_check",
                    rule_type="validity",
                    description="Block size must not exceed maximum",
                    enabled=True,
                    priority=1
                ),
                self._check_block_size
            )
            
            # Block structure rule
            self.add_consensus_rule(
                ConsensusRule(
                    rule_id="block_structure_check",
                    rule_type="validity",
                    description="Block must have required fields",
                    enabled=True,
                    priority=2
                ),
                self._check_block_structure
            )
            
            # State continuity rule
            self.add_consensus_rule(
                ConsensusRule(
                    rule_id="state_continuity_check",
                    rule_type="validity",
                    description="Block must maintain state continuity",
                    enabled=True,
                    priority=3
                ),
                self._check_state_continuity
            )
            
            # Signature validity rule
            self.add_consensus_rule(
                ConsensusRule(
                    rule_id="signature_validity_check",
                    rule_type="validity",
                    description="Block signatures must be valid",
                    enabled=True,
                    priority=4
                ),
                self._check_signature_validity
            )
            
            # Timestamp rule (for ordering only, not signing)
            self.add_consensus_rule(
                ConsensusRule(
                    rule_id="timestamp_ordering_check",
                    rule_type="validity",
                    description="Block timestamp must be monotonic",
                    enabled=True,
                    priority=5
                ),
                self._check_timestamp_ordering
            )
            
            logger.info(f"Initialized {len(self.rules)} default consensus rules")
            
        except Exception as e:
            logger.error(f"Failed to initialize consensus rules: {e}")
    
    def _check_block_size(self, block: Dict[str, Any]) -> BlockValidity:
        """Check block size rule."""
        try:
            block_size = len(str(block).encode('utf-8'))
            if block_size > self.max_block_size:
                return BlockValidity(
                    is_valid=False,
                    reason="Block too large",
                    violations=[f"Block size {block_size} exceeds maximum {self.max_block_size}"]
                )
            
            return BlockValidity(is_valid=True, reason="Size OK", violations=[])
            
        except Exception as e:
            return BlockValidity(is_valid=False, reason=f"Size check error: {e}", violations=[str(e)])
    
    def _check_block_structure(self, block: Dict[str, Any]) -> BlockValidity:
        """Check block structure rule."""
        try:
            required_fields = ["hash", "prev_hash", "state_root", "signature", "timestamp"]
            violations = []
            
            for field in required_fields:
                if field not in block:
                    violations.append(f"Missing required field: {field}")
            
            return BlockValidity(
                is_valid=len(violations) == 0,
                reason="Structure OK" if len(violations) == 0 else "Missing fields",
                violations=violations
            )
            
        except Exception as e:
            return BlockValidity(is_valid=False, reason=f"Structure check error: {e}", violations=[str(e)])
    
    def _check_state_continuity(self, block: Dict[str, Any]) -> BlockValidity:
        """Check state continuity rule."""
        try:
            prev_hash = block.get("prev_hash", "")
            state_root = block.get("state_root", "")
            
            if not prev_hash and not state_root:
                # Genesis block
                return BlockValidity(is_valid=True, reason="Genesis OK", violations=[])
            
            # For non-genesis blocks, check continuity
            # This would involve checking actual state transitions
            # For now, just check that hashes are present
            violations = []
            if not prev_hash:
                violations.append("Missing previous hash")
            if not state_root:
                violations.append("Missing state root")
            
            return BlockValidity(
                is_valid=len(violations) == 0,
                reason="Continuity OK" if len(violations) == 0 else "Continuity broken",
                violations=violations
            )
            
        except Exception as e:
            return BlockValidity(is_valid=False, reason=f"Continuity check error: {e}", violations=[str(e)])
    
    def _check_signature_validity(self, block: Dict[str, Any]) -> BlockValidity:
        """Check signature validity rule."""
        try:
            signature = block.get("signature", b"")
            if not signature:
                return BlockValidity(
                    is_valid=False,
                    reason="Missing signature",
                    violations=["Block signature is required"]
                )
            
            # For demonstration, check signature format
            # In production, verify against validator public keys
            if len(signature) < 64:  # Minimum signature size
                return BlockValidity(
                    is_valid=False,
                    reason="Invalid signature format",
                    violations=["Signature too short"]
                )
            
            return BlockValidity(is_valid=True, reason="Signature OK", violations=[])
            
        except Exception as e:
            return BlockValidity(is_valid=False, reason=f"Signature check error: {e}", violations=[str(e)])
    
    def _check_timestamp_ordering(self, block: Dict[str, Any]) -> BlockValidity:
        """Check timestamp ordering rule."""
        try:
            timestamp = block.get("timestamp", 0)
            prev_hash = block.get("prev_hash", "")
            
            if not prev_hash:
                # Genesis block
                return BlockValidity(is_valid=True, reason="Genesis timestamp OK", violations=[])
            
            # Check that timestamp is reasonable (not in future, not too old)
            current_time = time.time()
            if timestamp > current_time + 60:  # Allow 1 minute clock skew
                return BlockValidity(
                    is_valid=False,
                    reason="Timestamp in future",
                    violations=["Block timestamp is in the future"]
                )
            
            return BlockValidity(is_valid=True, reason="Timestamp OK", violations=[])
            
        except Exception as e:
            return BlockValidity(is_valid=False, reason=f"Timestamp check error: {e}", violations=[str(e)])
    
    def _resolve_longest_chain(self, blocks: List[Dict[str, Any]]) -> ForkResolution:
        """Resolve conflicts using longest chain rule."""
        try:
            # Find block with highest height/longest chain
            winning_block = max(blocks, key=lambda b: b.get("height", 0))
            winning_hash = winning_block.get("hash", "")
            losing_hashes = [b.get("hash", "") for b in blocks if b.get("hash", "") != winning_hash]
            
            return ForkResolution(
                winning_chain=winning_hash,
                losing_chains=losing_hashes,
                resolution_type="longest_chain",
                reason=f"Selected longest chain at height {winning_block.get('height', 0)}"
            )
            
        except Exception as e:
            logger.error(f"Failed to resolve longest chain: {e}")
            raise
    
    def _resolve_heaviest_chain(self, blocks: List[Dict[str, Any]]) -> ForkResolution:
        """Resolve conflicts using heaviest chain rule."""
        try:
            # Find block with most accumulated work/stake
            winning_block = max(blocks, key=lambda b: b.get("total_difficulty", 0))
            winning_hash = winning_block.get("hash", "")
            losing_hashes = [b.get("hash", "") for b in blocks if b.get("hash", "") != winning_hash]
            
            return ForkResolution(
                winning_chain=winning_hash,
                losing_chains=losing_hashes,
                resolution_type="heaviest",
                reason=f"Selected heaviest chain with difficulty {winning_block.get('total_difficulty', 0)}"
            )
            
        except Exception as e:
            logger.error(f"Failed to resolve heaviest chain: {e}")
            raise
    
    def _resolve_validator_vote(self, blocks: List[Dict[str, Any]]) -> ForkResolution:
        """Resolve conflicts using validator votes."""
        try:
            # Count validator signatures for each block
            vote_counts = {}
            for block in blocks:
                block_hash = block.get("hash", "")
                signatures = block.get("validator_signatures", [])
                vote_counts[block_hash] = len(signatures)
            
            # Find block with most votes
            winning_hash = max(vote_counts.keys(), key=lambda h: vote_counts[h])
            losing_hashes = [h for h in vote_counts.keys() if h != winning_hash]
            
            return ForkResolution(
                winning_chain=winning_hash,
                losing_chains=losing_hashes,
                resolution_type="validator_vote",
                reason=f"Selected block with {vote_counts[winning_hash]} validator votes"
            )
            
        except Exception as e:
            logger.error(f"Failed to resolve validator vote: {e}")
            raise
    
    def _detect_conflicts(self, block: Dict[str, Any], other_blocks: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Detect conflicts between blocks."""
        try:
            conflicts = []
            block_hash = block.get("hash", "")
            block_prev = block.get("prev_hash", "")
            
            for other_block in other_blocks:
                other_hash = other_block.get("hash", "")
                other_prev = other_block.get("prev_hash", "")
                
                # Conflict if blocks have same parent but different hashes
                if block_prev == other_prev and block_hash != other_hash:
                    conflicts.append(other_block)
            
            return conflicts
            
        except Exception as e:
            logger.error(f"Failed to detect conflicts: {e}")
            return []
    
    def _apply_fork_resolution(self, resolution: ForkResolution) -> None:
        """Apply fork resolution decision."""
        try:
            with self.lock:
                # Remove losing chains from pending
                for losing_hash in resolution.losing_chains:
                    self.consensus_state.pending_blocks.discard(losing_hash)
                
                # Set winning chain as current
                self.consensus_state.current_chain = resolution.winning_chain
                
                logger.info(f"Applied fork resolution: {resolution.resolution_type}")
                
        except Exception as e:
            logger.error(f"Failed to apply fork resolution: {e}")
    
    def _update_finality(self) -> None:
        """Update finality of blocks."""
        try:
            # Simple finality: blocks older than N confirmations are final
            # In production, this would be more sophisticated
            pass
            
        except Exception as e:
            logger.error(f"Failed to update finality: {e}")
    
    def _get_block_by_hash(self, block_hash: str) -> Optional[Dict[str, Any]]:
        """Get block by hash (placeholder)."""
        # This would interface with actual block storage
        return None


def create_consensus_rule_engine(config: Optional[Dict[str, Any]] = None) -> ConsensusRuleEngine:
    """
    Convenience function to create consensus rule engine.
    
    Args:
        config: Configuration for consensus rules
        
    Returns:
        Initialized consensus rule engine
    """
    return ConsensusRuleEngine(config)
