"""
Mutation Proposal Bus

Flask only emits proposals - Python becomes non-authoritative.

This transforms Flask from "god-mode runtime" to "client of deterministic mutation engine."
All mutations go through proposal bus, not direct execution.

API endpoints:
- POST /propose-transaction
- GET /proposal-status/{proposal_id}
- GET /pending-proposals
- GET /proposal-history

Flask can:
- query state
- propose mutations
- render responses
- NOT decide reality
"""

import hashlib
import json
import time
from typing import Dict, Any, List, Optional
from dataclasses import dataclass, asdict
from enum import Enum
import logging

logger = logging.getLogger(__name__)


class ProposalStatus(Enum):
    """Status of mutation proposals."""
    SUBMITTED = "submitted"
    ACCEPTED = "accepted"
    REJECTED = "rejected"
    COMMITTED = "committed"
    APPLIED = "applied"
    FAILED = "failed"


@dataclass(frozen=True)
class MutationProposal:
    """Mutation proposal from Flask to external service."""
    proposal_id: str
    capability: str
    canonical_ingress_bytes: str
    authority: str
    state_snapshot_ref: Optional[str]
    proposer: str
    timestamp: float
    metadata: Dict[str, Any]
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            'proposal_id': self.proposal_id,
            'capability': self.capability,
            'canonical_ingress_bytes': self.canonical_ingress_bytes,
            'authority': self.authority,
            'state_snapshot_ref': self.state_snapshot_ref,
            'proposer': self.proposer,
            'timestamp': self.timestamp,
            'metadata': self.metadata
        }


class MutationProposalBus:
    """
    Mutation Proposal Bus - Flask only emits proposals.
    
    This makes Python non-authoritative by routing all mutations
    through external deterministic mutation engine.
    """
    
    def __init__(self, external_service_url: str = "http://localhost:6001"):
        """
        Initialize mutation proposal bus.
        
        Args:
            external_service_url: URL of external mutation service
        """
        self.external_service_url = external_service_url
        self.proposal_cache: Dict[str, MutationProposal] = {}
        
        logger.info(f"🚌 Mutation Proposal Bus initialized - service: {external_service_url}")
    
    def propose_mutation(self, capability: str, canonical_ingress_bytes: str,
                        authority: str, proposer: str,
                        state_snapshot_ref: Optional[str] = None,
                        metadata: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        Propose a mutation to external service.
        
        Args:
            capability: Capability to execute
            canonical_ingress_bytes: Canonical ingress data
            authority: Authority requesting mutation
            proposer: Who is proposing the mutation
            state_snapshot_ref: Reference to state snapshot
            metadata: Additional metadata
            
        Returns:
            Proposal response
        """
        try:
            # Generate proposal ID
            proposal_id = hashlib.sha256(
                f"{capability}_{authority}_{time.time()}".encode()
            ).hexdigest()
            
            # Create proposal
            proposal = MutationProposal(
                proposal_id=proposal_id,
                capability=capability,
                canonical_ingress_bytes=canonical_ingress_bytes,
                authority=authority,
                state_snapshot_ref=state_snapshot_ref,
                proposer=proposer,
                timestamp=time.time(),
                metadata=metadata or {}
            )
            
            # Cache proposal
            self.proposal_cache[proposal_id] = proposal
            
            # Submit to external service
            response = self._submit_to_external_service(proposal)
            
            logger.info(f"📝 Mutation proposed: {proposal_id[:8]}...")
            return response
            
        except Exception as e:
            logger.error(f"❌ Failed to propose mutation: {e}")
            return {
                'success': False,
                'error': str(e),
                'proposal_id': None
            }
    
    def _submit_to_external_service(self, proposal: MutationProposal) -> Dict[str, Any]:
        """Submit proposal to external mutation service."""
        try:
            import requests
            
            # Convert to external ledger format
            from .external_mutation_ledger import TransactionProposal
            
            external_proposal = TransactionProposal(
                proposal_id=proposal.proposal_id,
                capability=proposal.capability,
                canonical_ingress_bytes=proposal.canonical_ingress_bytes,
                authority=proposal.authority,
                state_snapshot_ref=proposal.state_snapshot_ref,
                timestamp=proposal.timestamp,
                proposer=proposal.proposer,
                metadata=proposal.metadata
            )
            
            # Submit to external service
            response = requests.post(
                f"{self.external_service_url}/propose",
                json=asdict(external_proposal),
                timeout=30
            )
            
            if response.status_code == 200:
                return {
                    'success': True,
                    'proposal_id': proposal.proposal_id,
                    'response': response.json()
                }
            else:
                return {
                    'success': False,
                    'error': f"HTTP {response.status_code}: {response.text}",
                    'proposal_id': proposal.proposal_id
                }
                
        except Exception as e:
            logger.error(f"❌ Failed to submit to external service: {e}")
            return {
                'success': False,
                'error': str(e),
                'proposal_id': proposal.proposal_id
            }
    
    def get_proposal_status(self, proposal_id: str) -> Dict[str, Any]:
        """Get status of a proposal."""
        try:
            # Check cache first
            if proposal_id in self.proposal_cache:
                cached_proposal = self.proposal_cache[proposal_id]
                return {
                    'success': True,
                    'proposal_id': proposal_id,
                    'status': 'cached',
                    'proposal': cached_proposal.to_dict()
                }
            
            # Query external service
            import requests
            
            response = requests.get(
                f"{self.external_service_url}/proposal/{proposal_id}",
                timeout=10
            )
            
            if response.status_code == 200:
                return {
                    'success': True,
                    'proposal_id': proposal_id,
                    'status': response.json().get('status', 'unknown'),
                    'details': response.json()
                }
            else:
                return {
                    'success': False,
                    'error': f"HTTP {response.status_code}: {response.text}",
                    'proposal_id': proposal_id
                }
                
        except Exception as e:
            logger.error(f"❌ Failed to get proposal status: {e}")
            return {
                'success': False,
                'error': str(e),
                'proposal_id': proposal_id
            }
    
    def get_pending_proposals(self) -> Dict[str, Any]:
        """Get all pending proposals."""
        try:
            import requests
            
            response = requests.get(
                f"{self.external_service_url}/pending",
                timeout=10
            )
            
            if response.status_code == 200:
                return {
                    'success': True,
                    'pending_proposals': response.json()
                }
            else:
                return {
                    'success': False,
                    'error': f"HTTP {response.status_code}: {response.text}"
                }
                
        except Exception as e:
            logger.error(f"❌ Failed to get pending proposals: {e}")
            return {
                'success': False,
                'error': str(e)
            }
    
    def get_proposal_history(self, limit: int = 50) -> Dict[str, Any]:
        """Get proposal history."""
        try:
            import requests
            
            response = requests.get(
                f"{self.external_service_url}/history?limit={limit}",
                timeout=10
            )
            
            if response.status_code == 200:
                return {
                    'success': True,
                    'proposal_history': response.json()
                }
            else:
                return {
                    'success': False,
                    'error': f"HTTP {response.status_code}: {response.text}"
                }
                
        except Exception as e:
            logger.error(f"❌ Failed to get proposal history: {e}")
            return {
                'success': False,
                'error': str(e)
            }
    
    def get_service_health(self) -> Dict[str, Any]:
        """Get health of external service."""
        try:
            import requests
            
            response = requests.get(
                f"{self.external_service_url}/health",
                timeout=5
            )
            
            if response.status_code == 200:
                return {
                    'healthy': True,
                    'service_status': response.json()
                }
            else:
                return {
                    'healthy': False,
                    'error': f"HTTP {response.status_code}: {response.text}"
                }
                
        except Exception as e:
            logger.error(f"❌ Failed to get service health: {e}")
            return {
                'healthy': False,
                'error': str(e)
            }


# Global mutation proposal bus
_mutation_proposal_bus = None


def get_mutation_proposal_bus(external_service_url: str = "http://localhost:6001") -> MutationProposalBus:
    """Get global mutation proposal bus."""
    global _mutation_proposal_bus
    if _mutation_proposal_bus is None:
        _mutation_proposal_bus = MutationProposalBus(external_service_url)
    return _mutation_proposal_bus


def propose_mutation(capability: str, canonical_ingress_bytes: str,
                    authority: str, proposer: str,
                    state_snapshot_ref: Optional[str] = None,
                    metadata: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Propose mutation using global bus."""
    bus = get_mutation_proposal_bus()
    return bus.propose_mutation(
        capability, canonical_ingress_bytes, authority, proposer,
        state_snapshot_ref, metadata
    )


def get_proposal_status(proposal_id: str) -> Dict[str, Any]:
    """Get proposal status using global bus."""
    bus = get_mutation_proposal_bus()
    return bus.get_proposal_status(proposal_id)


def get_pending_proposals() -> Dict[str, Any]:
    """Get pending proposals using global bus."""
    bus = get_mutation_proposal_bus()
    return bus.get_pending_proposals()
