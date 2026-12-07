"""Safety user snapshot data for CLI scripts and Me³r DB view."""

from __future__ import annotations

from typing import Any

from musicchain.continuity.filters import is_junk_username, should_preserve_member
from musicchain.continuity.member_row import member_row_from_user, member_row_from_vault
from musicchain.continuity.store import ContinuityStore, continuity_store_path


def classify_users(users: list[Any]) -> dict[str, list[Any]]:
    preserved, junk, unverified, other = [], [], [], []
    for user in users:
        name = (getattr(user, "username", "") or "").strip()
        if should_preserve_member(user):
            preserved.append(user)
        elif is_junk_username(name):
            junk.append(user)
        elif not getattr(user, "is_verified", False):
            unverified.append(user)
        else:
            other.append(user)
    return {
        "preserved": preserved,
        "junk": junk,
        "unverified": unverified,
        "other": other,
    }


def build_vault_view(store: ContinuityStore | None = None) -> dict[str, Any]:
    store = store or ContinuityStore()
    active = store.active_reset()
    if not active:
        return {
            "store_path": str(store.path),
            "exists": store.path.exists(),
            "active_reset": None,
            "rows": [],
        }

    rows = store.list_snapshots(active.reset_id)
    return {
        "store_path": str(store.path),
        "exists": store.path.exists(),
        "active_reset": {
            "reset_id": active.reset_id,
            "reset_at": active.reset_at,
            "platform_version": active.platform_version,
            "user_count": active.user_count,
        },
        "rows": [member_row_from_vault(row) for row in rows],
    }


def build_live_mysql_view(session) -> dict[str, Any]:
    from blockchain_models import User

    users = User.query.filter(User.is_deleted.is_(False)).order_by(User.username).all()
    buckets = classify_users(users)
    preserved_rows = [member_row_from_user(user) for user in buckets["preserved"]]
    return {
        "backend": "mysql",
        "label": "MySQL (live)",
        "total_active": len(users),
        "preserved_count": len(buckets["preserved"]),
        "junk_count": len(buckets["junk"]),
        "unverified_count": len(buckets["unverified"]),
        "other_count": len(buckets["other"]),
        "preserved": preserved_rows,
        "junk_sample": [
            {
                "username": getattr(u, "username", ""),
                "email": getattr(u, "email", ""),
            }
            for u in buckets["junk"][:15]
        ],
        "junk_has_hbws": any(
            (getattr(u, "username", "") or "") == "hBWSBuhwxhwXHW" for u in buckets["junk"]
        ),
        "totals": _sum_member_rows(preserved_rows),
    }


def _sum_member_rows(rows: list[dict[str, Any]]) -> dict[str, float | int]:
    totals = {
        "mccc": 0.0,
        "fuel": 0.0,
        "gas": 0.0,
        "pia": 0,
        "tia": 0,
        "given_playtime": 0.0,
        "received_playtime": 0.0,
    }
    for row in rows:
        totals["mccc"] += float(row.get("mccc") or 0)
        totals["fuel"] += float(row.get("fuel") or 0)
        totals["gas"] += float(row.get("gas") or 0)
        totals["pia"] += int(row.get("pia") or 0)
        totals["tia"] += int(row.get("tia") or 0)
        totals["given_playtime"] += float(row.get("given_playtime") or 0)
        totals["received_playtime"] += float(row.get("received_playtime") or 0)
    return totals


def build_safety_snapshot_view(session) -> dict[str, Any]:
    """Combined live DB + continuity vault payload for Me³r / CLI."""
    live = build_live_mysql_view(session)
    vault = build_vault_view()
    if vault["rows"]:
        vault["totals"] = _sum_member_rows(vault["rows"])
    else:
        vault["totals"] = _sum_member_rows([])
    return {
        "live": live,
        "vault": vault,
        "vault_path": str(continuity_store_path()),
    }
