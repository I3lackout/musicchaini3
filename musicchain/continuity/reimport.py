"""Re-create verified member accounts after MySQL reset (email + password + resources)."""

from __future__ import annotations

import logging
from typing import Any

from musicchain.continuity.resources import apply_restored_account
from musicchain.continuity.restore import (
    _apply_continuity_profile,
    _apply_resources,
    _restore_seed_node,
    _restore_test_pilot,
)
from musicchain.continuity.store import ContinuityStore, normalize_email

logger = logging.getLogger(__name__)


def _after_claim_hooks(session, user) -> None:
    from musicchain.continuity.invite_prompt import notify_seed_node_after_claim, open_invite_window

    open_invite_window(user)
    try:
        notify_seed_node_after_claim(session, user)
    except Exception as exc:
        logger.warning("Post-reimport seed-node notification skipped: %s", exc)


def _account_from_payload(payload: dict[str, Any]) -> dict[str, Any]:
    return dict(payload.get("account") or {})


def _looks_freshly_reset(user, resources: dict[str, Any]) -> bool:
    """True when a post-reset account still has default-empty interaction/resource state."""
    pia = int(getattr(user, "pinteraction_balance", 0) or 0)
    tia = int(getattr(user, "tinteraction_balance", 0) or 0)
    mccc = float(getattr(user, "mccc_balance", 0) or 0)
    snap_pia = int(resources.get("pinteraction_balance") or 0)
    snap_tia = int(resources.get("tinteraction_balance") or 0)
    snap_mccc = float(resources.get("mccc_balance") or 0)
    snap_fuel = float(resources.get("fuel_balance") or 0)
    snap_gas = float(resources.get("gas_balance") or 0)
    return (
        (snap_pia > 0 and pia == 0)
        or (snap_tia > 0 and tia == 0)
        or (snap_mccc > 0 and mccc == 0)
        or (snap_fuel > 0 and float(getattr(user, "fuel_balance", 0) or 0) == 0)
        or (snap_gas > 0 and float(getattr(user, "gas_balance", 0) or 0) == 0)
    )


def _record_migration(session, user, payload: dict[str, Any], breakdown: dict[str, Any], *, reset_id: int) -> None:
    try:
        from musicchain.continuity.migration_ledger import record_protocol_migration_restore

        record_protocol_migration_restore(
            session,
            user,
            breakdown,
            reset_id=reset_id,
            legacy_user_id=payload.get("legacy_user_id"),
        )
    except Exception as exc:
        logger.warning("Migration ledger skipped for %s: %s", getattr(user, "email", "?"), exc)


def _merge_existing_member(session, user, *, reset_id: int, email: str, payload: dict[str, Any], store: ContinuityStore) -> bool:
    resources = payload.get("resources") or {}
    if not _looks_freshly_reset(user, resources):
        return False
    apply_restored_account(user, payload.get("account") or {})
    breakdown = _apply_resources(user, resources)
    _restore_test_pilot(session, user, payload.get("test_pilot") or {})
    _restore_seed_node(session, user, payload.get("seed_node") or {})
    _apply_continuity_profile(session, user, payload)
    _record_migration(session, user, payload, breakdown, reset_id=reset_id)
    _after_claim_hooks(session, user)
    session.commit()
    store.mark_restored(int(reset_id), email, int(user.id))
    return True


def reimport_preserved_members(
    session,
    *,
    reset_id: int | None = None,
    store: ContinuityStore | None = None,
) -> dict[str, Any]:
    """
    After admin seed, restore verified members from the continuity vault:
    same email, username, password_hash, verification flags, and resource balances.
    """
    from blockchain_models import User

    store = store or ContinuityStore()
    active = store.active_reset()
    rid = reset_id or (active.reset_id if active else None)
    if not rid:
        return {"imported": 0, "skipped": 0, "errors": [], "reset_id": None}

    rows = store.list_snapshots(int(rid))
    imported = 0
    skipped = 0
    errors: list[str] = []

    existing_emails = {
        normalize_email(u.email)
        for u in session.query(User.email).filter(User.is_deleted.is_(False)).all()
        if u.email
    }
    existing_usernames = {
        (u.username or "").strip()
        for u in session.query(User.username).filter(User.is_deleted.is_(False)).all()
        if u.username
    }

    for row in rows:
        email = normalize_email(row.get("email") or "")
        username = (row.get("username") or "").strip()
        payload = row.get("payload") or {}
        account = _account_from_payload(payload)

        if not email or not username:
            skipped += 1
            continue
        if row.get("restored_at"):
            skipped += 1
            continue
        if email in existing_emails:
            existing = (
                session.query(User)
                .filter(User.is_deleted.is_(False), User.email.ilike(email))
                .first()
            )
            if existing and _merge_existing_member(
                session,
                existing,
                reset_id=int(rid),
                email=email,
                payload=payload,
                store=store,
            ):
                imported += 1
                logger.info("Merged continuity resources into existing member %s", email)
            else:
                skipped += 1
            continue
        if username in existing_usernames:
            skipped += 1
            errors.append(f"username taken: {username}")
            continue

        password_hash = account.get("password_hash") or ""
        if not password_hash:
            skipped += 1
            errors.append(f"missing password_hash: {email}")
            continue

        try:
            user = User(
                username=username,
                email=email,
                password_hash=password_hash,
                is_verified=bool(account.get("is_verified", True)),
                email_verified=bool(account.get("email_verified", True)),
                is_admin=bool(account.get("is_admin", False)),
                is_active=True,
                is_deleted=False,
            )

            session.add(user)
            session.flush()

            apply_restored_account(user, account)
            resources = payload.get("resources") or {}
            breakdown = _apply_resources(user, resources)
            _restore_test_pilot(session, user, payload.get("test_pilot") or {})
            _restore_seed_node(session, user, payload.get("seed_node") or {})
            _apply_continuity_profile(session, user, payload)
            _record_migration(session, user, {**payload, "legacy_user_id": row.get("legacy_user_id")}, breakdown, reset_id=int(rid))
            _after_claim_hooks(session, user)

            session.commit()
            store.mark_restored(int(rid), email, int(user.id))

            existing_emails.add(email)
            existing_usernames.add(username)
            imported += 1
            logger.info("Re-imported member %s (%s)", username, email)
        except Exception as exc:
            session.rollback()
            errors.append(f"{email}: {exc}")
            logger.warning("Re-import failed for %s: %s", email, exc)

    return {
        "reset_id": int(rid),
        "imported": imported,
        "skipped": skipped,
        "errors": errors,
    }
