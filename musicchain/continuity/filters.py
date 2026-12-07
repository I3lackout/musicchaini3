"""Who to preserve across a platform refresh — verified members only, no junk bots."""

from __future__ import annotations

import re

RESERVED_USERNAMES = frozenset(
    {"MusicChain", "Isystem3", "I3LACKOUT", "!iThreei3!", "iThree", "i3"}
)

# Long alphanumeric blobs with heavy mixed case (e.g. hBWSBuhwxhwXHW bot signups).
_JUNK_BLOB_RE = re.compile(r"^[A-Za-z0-9]{12,}$")


def is_junk_username(username: str) -> bool:
    """True for random-looking bot usernames that should not be preserved."""
    name = (username or "").strip()
    if not name or name in RESERVED_USERNAMES:
        return False
    if not _JUNK_BLOB_RE.match(name):
        return False
    if re.search(r"[._-]", name):
        return False
    upper = sum(1 for c in name if c.isupper())
    lower = sum(1 for c in name if c.islower())
    # Mixed-case noise without word separators.
    return upper >= 4 and lower >= 3 and len(name) >= 12


def should_preserve_member(user) -> bool:
    """
    Export + re-import only verified members with a real email.
    Junk bot names and system accounts are excluded.
    """
    if getattr(user, "is_deleted", False):
        return False
    if not getattr(user, "is_verified", False):
        return False

    username = (getattr(user, "username", "") or "").strip()
    if not username or username in RESERVED_USERNAMES:
        return False
    if is_junk_username(username):
        return False

    email = (getattr(user, "email", "") or "").strip()
    if not email or "@" not in email:
        return False

    return True
