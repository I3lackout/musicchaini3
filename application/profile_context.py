"""Resolve profile owner context from request paths (/user/<username>/…)."""

from __future__ import annotations

from typing import Optional, Tuple

# Profile blueprint lives under /user/ but these segments are routes, not usernames.
_RESERVED_USER_PATH_SEGMENTS = frozenset({
    "biography",
    "profile_information",
    "settings",
    "uploaded_tracks",
    "upload-profile-picture-page",
    "upload-background-picture-page",
    "upload_profile_picture_page",
    "upload_background_picture_page",
})


def resolve_profile_owner_from_path(path: str) -> Tuple[Optional[str], Optional[int]]:
    """
  Return (username, user_id) only when /user/<segment>/… refers to a real user profile.

  Settings pages like /user/biography must not set profile_username to "biography".
  """
    if not path.startswith("/user/"):
        return None, None

    parts = [p for p in path.split("/") if p]
    if len(parts) < 2 or parts[0] != "user":
        return None, None

    candidate = parts[1]
    if not candidate or candidate in _RESERVED_USER_PATH_SEGMENTS:
        return None, None

    from blockchain_models import User

    row = (
        User.query.filter_by(username=candidate)
        .with_entities(User.id, User.username)
        .first()
    )
    if not row:
        return None, None

    return row.username, row.id
