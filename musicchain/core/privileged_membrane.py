"""
Privileged mutation membrane — lightweight capability gate for high-risk writes.

Unlike the full CapabilityExecutionGateway (rust consensus path), this membrane:
  1. Registers known privileged capabilities
  2. Appends an append-only journal entry (best-effort)
  3. Returns a ticket that callers must hold before mutating

Wired for: track.upload, interaction.claim, user.ban, user.balance_adjust
"""

from __future__ import annotations

import logging
import time
import uuid
from dataclasses import asdict, dataclass, field
from typing import Any, Dict, Optional

logger = logging.getLogger(__name__)

PRIVILEGED_CAPABILITIES = frozenset(
    {
        "track.upload",
        "interaction.claim",
        "user.ban",
        "user.balance_adjust",
        "consensus.transaction",  # already used by blockchain_processor
    }
)


@dataclass(frozen=True)
class MembraneTicket:
    capability_id: str
    ticket_id: str
    actor_user_id: Optional[int]
    subject_user_id: Optional[int]
    issued_at: float
    journal_ok: bool = False
    semantic_ok: bool = False
    payload_digest: Optional[str] = None
    notes: tuple = field(default_factory=tuple)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def _ensure_semantic_registration() -> None:
    """Register privileged caps into SemanticRegistry (idempotent)."""
    try:
        from musicchain.core.semantic_separation import (
            SemanticDomain,
            SemanticIdentifier,
            SemanticLayer,
            TransportMechanism,
            get_semantic_registry,
        )

        registry = get_semantic_registry()
        specs = (
            ("track.upload", SemanticDomain.TRACK, "upload", "python"),
            ("interaction.claim", SemanticDomain.INTERACTION, "claim", "python"),
            ("user.ban", SemanticDomain.USER, "ban", "python"),
            ("user.balance_adjust", SemanticDomain.USER, "balance_adjust", "python"),
        )
        for cap_id, domain, action, authority in specs:
            if registry.get_capability_semantic(cap_id):
                continue
            semantic = SemanticIdentifier(
                layer=SemanticLayer.CAPABILITY,
                domain=domain,
                action=action,
                mechanism=TransportMechanism.HTTP_SYNC,
                authority=authority,
            )
            # old_identifier kept identical so get_capability_semantic(cap_id) works
            registry.register_semantic_mapping(cap_id, semantic)
            # to_capability_id() == f"{domain}.{action}" which matches cap_id for these specs
            registry._capability_registry[cap_id] = semantic
    except Exception as exc:
        logger.debug("semantic registration skipped: %s", exc)


def _append_journal(capability_id: str, data: Dict[str, Any]) -> bool:
    try:
        from musicchain.core.append_only_journal import JournalEntryType, get_journal

        journal = get_journal()
        entry, err = journal.append_entry(
            JournalEntryType.AUTHORITY_EVENT,
            {
                "membrane": "privileged",
                "capability_id": capability_id,
                **data,
            },
            authority="privileged_membrane",
        )
        return entry is not None and not err
    except Exception as exc:
        logger.debug("privileged journal append skipped: %s", exc)
        return False


def enter_privileged_mutation(
    capability_id: str,
    *,
    actor_user_id: Optional[int] = None,
    subject_user_id: Optional[int] = None,
    payload: Optional[Dict[str, Any]] = None,
    require_registered: bool = True,
) -> MembraneTicket:
    """
    Enter the privileged mutation membrane.

    Raises PermissionError if capability is unknown and require_registered=True.
    """
    cap = (capability_id or "").strip()
    if cap not in PRIVILEGED_CAPABILITIES:
        if require_registered:
            raise PermissionError(f"Unknown privileged capability: {cap}")
    _ensure_semantic_registration()

    semantic_ok = False
    try:
        from musicchain.core.semantic_separation import get_semantic_registry

        semantic_ok = get_semantic_registry().get_capability_semantic(cap) is not None
    except Exception:
        semantic_ok = False

    ticket_id = uuid.uuid4().hex
    payload = dict(payload or {})
    journal_ok = _append_journal(
        cap,
        {
            "ticket_id": ticket_id,
            "actor_user_id": actor_user_id,
            "subject_user_id": subject_user_id,
            "payload_keys": sorted(payload.keys()),
            "ts": time.time(),
        },
    )
    notes = []
    if not journal_ok:
        notes.append("journal_soft_fail")
    if not semantic_ok:
        notes.append("semantic_unregistered")

    ticket = MembraneTicket(
        capability_id=cap,
        ticket_id=ticket_id,
        actor_user_id=int(actor_user_id) if actor_user_id is not None else None,
        subject_user_id=int(subject_user_id) if subject_user_id is not None else None,
        issued_at=time.time(),
        journal_ok=journal_ok,
        semantic_ok=semantic_ok,
        notes=tuple(notes),
    )
    logger.info(
        "privileged membrane enter cap=%s ticket=%s actor=%s subject=%s",
        cap,
        ticket_id[:12],
        actor_user_id,
        subject_user_id,
    )
    return ticket


__all__ = [
    "PRIVILEGED_CAPABILITIES",
    "MembraneTicket",
    "enter_privileged_mutation",
]
