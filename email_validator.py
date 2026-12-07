"""
Lightweight local fallback for the optional ``email_validator`` dependency used by
WTForms' ``Email`` validator.  It implements the minimal subset required so we
can validate addresses without pulling the external package (which is often
unavailable in restricted environments).
"""

import re
from types import SimpleNamespace


class EmailNotValidError(ValueError):
    """Exception raised when an email address fails basic validation."""


_EMAIL_RE = re.compile(
    r"^(?P<local>[a-zA-Z0-9.!#$%&'*+/=?^_`{|}~-]+)@(?P<domain>[a-zA-Z0-9.-]+\.[a-zA-Z]{2,})$"
)


def validate_email(email, *, allow_smtputf8=False, allow_empty_local=False, **kwargs):
    """
    Minimal validator compatible with the external API.

    Returns a SimpleNamespace with the normalised address if valid, otherwise
    raises ``EmailNotValidError``.
    """
    if email is None:
        raise EmailNotValidError("Email address is required.")

    if isinstance(email, bytes):
        email = email.decode("utf-8", "ignore")

    email = email.strip()
    if not email:
        raise EmailNotValidError("Email address is required.")

    match = _EMAIL_RE.match(email)
    if not match:
        raise EmailNotValidError("Email address is not valid.")

    local = match.group("local")
    domain = match.group("domain")

    if not local and not allow_empty_local:
        raise EmailNotValidError("Email address local part is empty.")

    if not allow_smtputf8 and any(ord(ch) > 127 for ch in email):
        raise EmailNotValidError("Email address must be ASCII.")

    normalized = f"{local}@{domain}".lower()
    return SimpleNamespace(email=normalized, original=email)


__all__ = ["EmailNotValidError", "validate_email"]
