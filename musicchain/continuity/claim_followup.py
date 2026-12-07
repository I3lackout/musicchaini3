"""Post-restore follow-ups — new-era freebie + invite prompt (incl. already-restored members)."""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any

from musicchain.continuity.freebie_policy import NEW_ERA_FREEBIE
from musicchain.continuity.invite_prompt import (
    _save_meta,
    _user_meta,
    _utc_now,
    invite_prompt_status,
    notify_seed_node_after_claim,
    open_invite_window,
)
from musicchain.continuity.store import ContinuityStore, normalize_email

logger = logging.getLogger(__name__)


def new_era_freebie_claimed(user) -> bool:
    meta = _user_meta(user)
    if not meta.get("continuity_new_era_freebie_claimed_at"):
        return False
    recorded = meta.get("continuity_new_era_freebie") or {}
    if not recorded:
        # Marked claimed before we stored pack amounts — allow one follow-up claim.
        return False
    for key, expected in NEW_ERA_FREEBIE.items():
        if key not in recorded:
            return False
        rec = recorded[key]
        exp = expected
        if isinstance(exp, float):
            if abs(float(rec) - float(exp)) > 1e-6:
                return False
        elif int(rec) != int(exp):
            return False
    return True


def mark_new_era_freebie_claimed(user) -> None:
    meta = _user_meta(user)
    meta["continuity_new_era_freebie_claimed_at"] = _utc_now().isoformat(timespec="seconds")
    meta["continuity_new_era_freebie"] = dict(NEW_ERA_FREEBIE)
    _save_meta(user, meta)


def apply_new_era_freebie_additive(user) -> dict[str, float | int]:
    """Stack new-era pack on current balances (once)."""
    upgrade = dict(NEW_ERA_FREEBIE)
    user.mccc_balance = float(getattr(user, "mccc_balance", 0) or 0) + float(upgrade["mccc"])
    user.fuel_balance = float(getattr(user, "fuel_balance", 0) or 0) + float(upgrade["fuel"])
    user.gas_balance = float(getattr(user, "gas_balance", 0) or 0) + float(upgrade["gas"])
    user.pinteraction_balance = int(getattr(user, "pinteraction_balance", 0) or 0) + int(
        upgrade["pinteractions"]
    )
    user.tinteraction_balance = int(getattr(user, "tinteraction_balance", 0) or 0) + int(
        upgrade["tinteractions"]
    )
    user.free_mccc = 0.0
    user.free_fuel = 0.0
    user.free_gas = 0.0
    user.free_pinteractions = 0
    user.free_tinteractions = 0
    if not getattr(user, "freebie_claimed_at", None):
        user.freebie_claimed_at = _utc_now()
    mark_new_era_freebie_claimed(user)
    return upgrade


def vault_row_restored(store: ContinuityStore, email: str) -> dict[str, Any] | None:
    row = store.snapshot_for_email(normalize_email(email))
    if not row or not row.get("restored_at"):
        return None
    return row


def continuity_followup_status(session, user, store: ContinuityStore | None = None) -> dict[str, Any]:
    """What the member still needs after vault restore (no DB writes)."""
    store = store or ContinuityStore()
    email = normalize_email(getattr(user, "email", "") or "")
    row = vault_row_restored(store, email)
    meta = _user_meta(user)

    needs_freebie = bool(row) and not new_era_freebie_claimed(user)
    invite = invite_prompt_status(session, user)
    needs_invite = bool(row) and (
        invite.get("show_invite_prompt")
        or (
            not meta.get("continuity_invite_deadline")
            and not meta.get("continuity_invite_skipped")
            and not meta.get("continuity_invite_linked_at")
        )
    )

    return {
        "vault_restored": bool(row),
        "needs_new_era_freebie": needs_freebie,
        "needs_invite_prompt": needs_invite,
        "show_claim_upgrade": needs_freebie,
        "new_era_freebie": dict(NEW_ERA_FREEBIE),
        "invite_prompt": invite,
        "show_continuity_modal": needs_freebie or needs_invite or invite.get("show_invite_prompt"),
    }


def apply_pending_followups(
    session,
    user,
    store: ContinuityStore | None = None,
    *,
    vault_row: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Apply missing new-era freebie + open invite window for already-restored members."""
    store = store or ContinuityStore()
    email = normalize_email(getattr(user, "email", "") or "")
    row = vault_row or vault_row_restored(store, email)
    if not row:
        return {"success": False, "error": "No restored vault snapshot for this account."}

    applied: list[str] = []
    upgrade: dict[str, float | int] | None = None

    if not new_era_freebie_claimed(user):
        upgrade = apply_new_era_freebie_additive(user)
        applied.append("new_era_freebie")
        try:
            from musicchain.continuity.migration_ledger import record_protocol_migration_restore

            record_protocol_migration_restore(
                session,
                user,
                {
                    "stacking": "additive_new_era_freebie",
                    "new_freebie_upgrade": upgrade,
                    "totals_applied": {
                        "mccc": float(user.mccc_balance or 0),
                        "fuel": float(user.fuel_balance or 0),
                        "gas": float(user.gas_balance or 0),
                        "pinteractions": int(user.pinteraction_balance or 0),
                        "tinteractions": int(user.tinteraction_balance or 0),
                    },
                },
                reset_id=row.get("reset_id"),
                legacy_user_id=row.get("legacy_user_id"),
            )
        except Exception as exc:
            logger.warning("Follow-up ledger skipped: %s", exc)

    meta = _user_meta(user)
    if not meta.get("continuity_invite_deadline") and not meta.get("continuity_invite_skipped"):
        open_invite_window(user)
        applied.append("invite_window")

    if applied:
        session.commit()
        try:
            notify_seed_node_after_claim(session, user)
            session.commit()
        except Exception as exc:
            logger.warning("Seed-node notification skipped: %s", exc)
    else:
        session.commit()

    invite = invite_prompt_status(session, user)
    needs_invite = bool(invite.get("show_invite_prompt")) or "invite_window" in applied

    return {
        "success": True,
        "applied": applied,
        "new_era_freebie": upgrade,
        "invite_prompt": invite,
        "needs_invite_prompt": needs_invite,
        "message": _followup_message(applied),
        "balances": {
            "mccc": float(getattr(user, "mccc_balance", 0) or 0),
            "fuel": float(getattr(user, "fuel_balance", 0) or 0),
            "gas": float(getattr(user, "gas_balance", 0) or 0),
        },
    }


def _followup_message(applied: list[str]) -> str:
    if "new_era_freebie" in applied and "invite_window" in applied:
        return "New-era freebie claimed. Were you invited? Link your inviter within 72h."
    if "new_era_freebie" in applied:
        return "New-era freebie pack claimed (3.1333 McCC · 15 Fuel · 31 Gas · 130 PIA/TIA)."
    if "invite_window" in applied:
        return "Invite window opened — link your inviter within 72h if you have a code."
    return "Already up to date."
