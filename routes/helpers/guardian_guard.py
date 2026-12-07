"""Shared Flask helper for fail-closed I3 Guardian enforcement across routes."""

from __future__ import annotations

from typing import Optional, Tuple

from flask import Response, jsonify, request
from flask_login import current_user

from extensions import db
from musicchain.security.i3_guardian import enforce_guardian_or_fail_closed


def guardian_block_response(
    user_id: Optional[int],
    scope: str,
    *,
    label: str = "Action",
) -> Optional[Tuple[Response, int]]:
    """Return a 403 JSON response tuple if I3 Guardian restricts the user/scope, else None."""
    if user_id is None:
        return (
            jsonify(
                {
                    "success": False,
                    "ok": False,
                    "error": f"{label} restricted by I3 Guardian: missing user identity.",
                    "reason": "guardian_restricted",
                    "guardian_scope": scope,
                }
            ),
            403,
        )
    decision = enforce_guardian_or_fail_closed(db.session, user_id=int(user_id), scope=scope)
    if decision.allowed:
        return None
    return (
        jsonify(
            {
                "success": False,
                "ok": False,
                "error": f"{label} restricted by I3 Guardian: {decision.reason}",
                "reason": "guardian_restricted",
                "guardian_scope": scope,
                "sanction_id": decision.sanction_id,
            }
        ),
        403,
    )


def register_guardian_write_guard(bp, scope: str, *, label: str = "Action") -> None:
    """Attach a fail-closed I3 Guardian before_request guard for mutating requests on a Blueprint."""

    @bp.before_request
    def _guardian_write_before_request():
        if request.method not in ("POST", "PUT", "PATCH", "DELETE"):
            return None
        if not getattr(current_user, "is_authenticated", False):
            return None
        return guardian_block_response(current_user.id, scope, label=label)
