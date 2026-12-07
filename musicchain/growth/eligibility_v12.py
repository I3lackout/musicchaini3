"""Creator Eligibility V1.2 — Centralized Publishing Gate (3 verified distinct socials)."""

from __future__ import annotations

import os
from dataclasses import asdict, dataclass
from typing import Any, Optional

from flask import current_app, has_app_context

from datetime_utils import utc_now_naive
from musicchain.models.social_verification_store import (
    CreatorSocialAuditLogRow,
    CreatorSocialVerificationRow,
)

REQUIRED_VERIFIED_SOCIALS = 3
ERR_SOCIAL_VERIFICATION_REQUIRED = "CREATOR_SOCIAL_VERIFICATION_REQUIRED"

ELIGIBILITY_STATES = (
    "REGISTERED",
    "CREATOR_CANDIDATE",
    "SOCIAL_PENDING",
    "SOCIAL_VERIFIED",
    "PUBLISHING_ELIGIBLE",
    "PUBLISHING_RESTRICTED",
)


def is_social_gate_v12_enabled() -> bool:
    """Feature flag default MUST be False until explicitly enabled after migration & approval."""
    if has_app_context() and "CREATOR_SOCIAL_GATE_V12_ENABLED" in current_app.config:
        val = current_app.config.get("CREATOR_SOCIAL_GATE_V12_ENABLED")
        if isinstance(val, bool):
            return val
        return str(val).strip().lower() in {"1", "true", "yes", "on"}
    raw = os.getenv("CREATOR_SOCIAL_GATE_V12_ENABLED", "false")
    return str(raw).strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class CreatorPublishingDecision:
    can_publish: bool
    can_save_draft: bool
    state: str
    social_gate_enabled: bool
    email_verified: bool
    creator_profile_complete: bool
    verified_social_count: int
    required_social_count: int
    valid_providers: list[str]
    trust_requirements_met: bool
    upload_limits_met: bool
    upload_suspended: bool
    trust_score: float
    trust_level: int
    trust_level_label: str
    daily_upload_limit: Optional[int]
    error_code: Optional[str]
    reason: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _creator_profile_complete(session, user) -> bool:
    from blockchain_models import Artist
    from musicchain.growth.service import _load_role_meta

    meta = _load_role_meta(user)
    artist_row = session.query(Artist).filter_by(username=user.username).first()
    artistname = (meta.get("artistname") or getattr(artist_row, "name", None) or getattr(user, "name", None) or "").strip()
    genre = (meta.get("primary_genre") or getattr(artist_row, "genre", None) or getattr(user, "genre", None) or "").strip()
    bio = (getattr(user, "biography", None) or "").strip()
    return bool(artistname and (genre or bio or meta.get("creator_onboarding_completed_at")))


def _valid_social_providers(session, user_id: int) -> tuple[list[str], bool]:
    """Return `(valid_distinct_providers, had_revoked_or_expired)` from the unified authoritative store."""
    from musicchain.growth.social_verification import revalidate_user_socials

    now = utc_now_naive()
    rows = revalidate_user_socials(session, int(user_id), commit=False)
    valid: set[str] = set()
    had_inactive = False
    for row in rows:
        if row.is_currently_valid(now=now):
            valid.add(row.provider)
        elif row.status in {"expired", "revoked"}:
            had_inactive = True
    return sorted(valid), had_inactive


def evaluate_creator_publishing_eligibility(
    session,
    user,
    *,
    force_v12: Optional[bool] = None,
) -> CreatorPublishingDecision:
    """Evaluate strict V1.2 creator publishing policy across TrustLedger, quotas, and 3 verified socials."""
    from blockchain_models import get_remaining_uploads
    from musicchain.core.eligibility_engine import evaluate_result
    from musicchain.growth.service import _is_account_security_restricted

    gate_enabled = is_social_gate_v12_enabled() if force_v12 is None else bool(force_v12)
    uid = int(user.id)

    email_ok = bool(getattr(user, "email_verified", False) or getattr(user, "is_verified", False))
    profile_ok = _creator_profile_complete(session, user)
    suspended = _is_account_security_restricted(session, user)
    trust_res = evaluate_result(user)
    trust_ok = bool(trust_res.public_release)
    limits_ok = bool(get_remaining_uploads(user))

    try:
        valid_providers, had_inactive = _valid_social_providers(session, uid)
    except Exception:
        # Fail closed when V1.2 gate is enabled; stay non-blocking when flag is disabled.
        valid_providers, had_inactive = [], False

    verified_count = len(valid_providers)
    social_ok = (not gate_enabled) or (verified_count >= REQUIRED_VERIFIED_SOCIALS)

    if gate_enabled:
        can_publish = bool(
            email_ok
            and profile_ok
            and social_ok
            and trust_ok
            and limits_ok
            and not suspended
        )
    else:
        # Flag disabled (default rollback mode): preserve existing TrustBlock + Quota policy
        can_publish = bool(trust_ok and limits_ok and not suspended)
    can_save_draft = bool(trust_res.can_upload and limits_ok and not suspended)

    if suspended:
        state = "PUBLISHING_RESTRICTED"
    elif can_publish:
        state = "PUBLISHING_ELIGIBLE"
    elif gate_enabled and had_inactive and verified_count < REQUIRED_VERIFIED_SOCIALS:
        state = "PUBLISHING_RESTRICTED"
    elif gate_enabled and verified_count >= REQUIRED_VERIFIED_SOCIALS:
        state = "SOCIAL_VERIFIED"
    elif gate_enabled and profile_ok:
        state = "SOCIAL_PENDING"
    elif profile_ok:
        state = "CREATOR_CANDIDATE"
    else:
        state = "REGISTERED"

    error_code: Optional[str] = None
    if not can_publish:
        if suspended:
            error_code = "ACCOUNT_UPLOAD_SUSPENDED"
            reason = "Publishing is suspended for this account."
        elif gate_enabled and not email_ok:
            error_code = "EMAIL_VERIFICATION_REQUIRED"
            reason = "Confirm your email address before publishing tracks publicly."
        elif gate_enabled and not profile_ok:
            error_code = "CREATOR_PROFILE_INCOMPLETE"
            reason = "Complete your Creator Onboarding profile before publishing publicly."
        elif gate_enabled and verified_count < REQUIRED_VERIFIED_SOCIALS:
            error_code = ERR_SOCIAL_VERIFICATION_REQUIRED
            remaining = REQUIRED_VERIFIED_SOCIALS - verified_count
            reason = (
                f"Public publishing requires {REQUIRED_VERIFIED_SOCIALS} independently verified social accounts "
                f"from distinct platforms ({verified_count}/{REQUIRED_VERIFIED_SOCIALS} verified; "
                f"{remaining} more required). You can still save private drafts."
            )
        elif not trust_ok:
            error_code = "TRUST_LEVEL_INSUFFICIENT"
            reason = (
                f"Trust score {trust_res.trust_score:.1f}/100 ({trust_res.level_label}) "
                f"only allows private drafts until Level 2 Verified Creator (50+)."
            )
        elif not limits_ok:
            error_code = "UPLOAD_QUOTA_EXCEEDED"
            reason = "Upload limit reached for your Membership."
        else:
            error_code = ERR_SOCIAL_VERIFICATION_REQUIRED
            reason = "Publishing requirements are not satisfied."
    else:
        reason = "All publishing requirements satisfied."

    return CreatorPublishingDecision(
        can_publish=can_publish,
        can_save_draft=can_save_draft,
        state=state,
        social_gate_enabled=gate_enabled,
        email_verified=email_ok,
        creator_profile_complete=profile_ok,
        verified_social_count=verified_count,
        required_social_count=REQUIRED_VERIFIED_SOCIALS,
        valid_providers=valid_providers,
        trust_requirements_met=trust_ok,
        upload_limits_met=limits_ok,
        upload_suspended=suspended,
        trust_score=float(trust_res.trust_score),
        trust_level=int(trust_res.level),
        trust_level_label=str(trust_res.level_label),
        daily_upload_limit=trust_res.daily_upload_limit,
        error_code=error_code,
        reason=reason,
    )


def audit_publish_denied(session, user, decision: CreatorPublishingDecision, *, endpoint: str) -> None:
    """Persist structured denial audit entry when CreatorSocialAuditLogRow table exists."""
    try:
        session.add(
            CreatorSocialAuditLogRow(
                user_id=int(user.id),
                provider=None,
                action="publish_denied",
                actor_user_id=int(user.id),
                detail_json={
                    "endpoint": endpoint,
                    "error_code": decision.error_code,
                    "state": decision.state,
                    "verified_social_count": decision.verified_social_count,
                },
                created_at=utc_now_naive(),
            )
        )
        session.flush()
    except Exception:
        pass


def decision_error_payload(decision: CreatorPublishingDecision) -> dict[str, Any]:
    return {
        "success": False,
        "error": decision.reason,
        "error_code": decision.error_code or ERR_SOCIAL_VERIFICATION_REQUIRED,
        "eligibility": decision.to_dict(),
    }


def is_draft_requested(payload=None) -> bool:
    """Return True when caller explicitly requests saving a private draft instead of publishing."""
    if not payload:
        return False
    vis = str(payload.get("visibility") or "").strip().lower()
    if vis in {"draft", "private"}:
        return True
    raw_priv = payload.get("is_private") or payload.get("make_private") or payload.get("draft_only")
    return str(raw_priv or "").strip().lower() in {"1", "true", "on", "yes"}


def enforce_upload_publish_gate(
    session,
    user,
    *,
    want_draft: bool = False,
    endpoint: str = "upload",
    force_v12: Optional[bool] = None,
) -> tuple[bool, bool, int, CreatorPublishingDecision]:
    """Central gate returning `(allowed, save_as_draft, http_status, decision)`."""
    decision = evaluate_creator_publishing_eligibility(session, user, force_v12=force_v12)

    if want_draft:
        if decision.can_save_draft:
            return True, True, 200, decision
        audit_publish_denied(session, user, decision, endpoint=f"{endpoint}:draft")
        return False, True, 403, decision

    if not decision.social_gate_enabled:
        # Rollback/legacy mode: Level 0 denied, Level 1 draft-only, Level 2+ public.
        if not decision.can_save_draft:
            return False, False, 403, decision
        save_as_draft = not decision.can_publish
        return True, save_as_draft, 200, decision

    # Strict V1.2 public publishing gate: never silently publish without >= 3 verified socials.
    if decision.can_publish:
        return True, False, 200, decision

    audit_publish_denied(session, user, decision, endpoint=endpoint)
    return False, False, 403, decision

