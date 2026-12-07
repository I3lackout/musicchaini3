"""Creator Identity challenge token for HTML <head> proof meta tags."""

from __future__ import annotations

from typing import Optional


def challenge_token_for_user_id(user_id: int) -> Optional[str]:
    """Load or create the per-user MCI3-… challenge token."""
    try:
        from extensions import db
        from musicchain.identity.creator_identity import ensure_creator_identity
        from musicchain.models.identity_chain_store import CreatorIdentityRow

        models = {"CreatorIdentityRow": CreatorIdentityRow}
        row = ensure_creator_identity(db.session, int(user_id), models)
        return row.challenge_token if row else None
    except Exception:
        return None


def resolve_identity_challenge_token_for_request(path: str, current_user) -> Optional[str]:
    """
    Token for <meta name="musicchain-proof"> on this response.

    Profile pages (/user/<username>) expose the profile owner's token so website
  verification can fetch the public profile URL. Other pages use the logged-in user.
    """
    from application.profile_context import resolve_profile_owner_from_path

    _username, profile_user_id = resolve_profile_owner_from_path(path or "")
    if profile_user_id:
        return challenge_token_for_user_id(profile_user_id)

    if (
        current_user
        and getattr(current_user, "is_authenticated", False)
        and current_user.is_authenticated
    ):
        return challenge_token_for_user_id(int(current_user.id))

    return None
