"""Creator Eligibility V1.2 — Social Account Verification Service (anti-abuse, single-use challenge & OAuth)."""

from __future__ import annotations

import hashlib
import logging
import os
import re
import secrets
from datetime import timedelta
from typing import Any, Callable, Dict, Optional, Tuple
from urllib.parse import urlparse

from sqlalchemy.exc import IntegrityError

from datetime_utils import utc_now_naive
from musicchain.models.social_verification_store import (
    CreatorSocialAuditLogRow,
    CreatorSocialChallengeRow,
    CreatorSocialVerificationRow,
)

logger = logging.getLogger(__name__)

VERIFICATION_TTL_DAYS = 90
CHALLENGE_TTL_MINUTES = 30
MAX_INITIATE_PER_HOUR = 15

PROVIDER_ALIASES = {
    "twitter": "x",
    "x": "x",
    "yt": "youtube",
    "youtube": "youtube",
    "sc": "soundcloud",
    "soundcloud": "soundcloud",
    "ig": "instagram",
    "instagram": "instagram",
    "tt": "tiktok",
    "tiktok": "tiktok",
    "sp": "spotify",
    "spotify": "spotify",
    "bc": "bandcamp",
    "bandcamp": "bandcamp",
    "mc": "mixcloud",
    "mixcloud": "mixcloud",
    "fb": "facebook",
    "facebook": "facebook",
}

SOCIAL_PROVIDER_CATALOG: Dict[str, Dict[str, Any]] = {
    "youtube": {
        "label": "YouTube",
        "placeholder": "https://www.youtube.com/@yourhandle",
        "oauth_env_keys": ("GOOGLE_CLIENT_ID", "GOOGLE_CLIENT_SECRET"),
    },
    "soundcloud": {
        "label": "SoundCloud",
        "placeholder": "https://soundcloud.com/yourhandle",
        "oauth_env_keys": ("SOUNDCLOUD_CLIENT_ID", "SOUNDCLOUD_CLIENT_SECRET"),
    },
    "instagram": {
        "label": "Instagram",
        "placeholder": "https://www.instagram.com/yourhandle",
        "oauth_env_keys": ("INSTAGRAM_APP_ID", "INSTAGRAM_APP_SECRET"),
    },
    "tiktok": {
        "label": "TikTok",
        "placeholder": "https://www.tiktok.com/@yourhandle",
        "oauth_env_keys": ("TIKTOK_CLIENT_KEY", "TIKTOK_CLIENT_SECRET"),
    },
    "x": {
        "label": "X (Twitter)",
        "placeholder": "https://x.com/yourhandle",
        "oauth_env_keys": ("X_CLIENT_ID", "X_CLIENT_SECRET"),
    },
    "spotify": {
        "label": "Spotify",
        "placeholder": "https://open.spotify.com/artist/<id>",
        "oauth_env_keys": ("SPOTIFY_CLIENT_ID", "SPOTIFY_CLIENT_SECRET"),
    },
    "bandcamp": {
        "label": "Bandcamp",
        "placeholder": "https://yourartist.bandcamp.com",
        "oauth_env_keys": (),
    },
    "mixcloud": {
        "label": "Mixcloud",
        "placeholder": "https://www.mixcloud.com/yourhandle",
        "oauth_env_keys": (),
    },
    "facebook": {
        "label": "Facebook",
        "placeholder": "https://www.facebook.com/yourpage",
        "oauth_env_keys": ("FACEBOOK_APP_ID", "FACEBOOK_APP_SECRET"),
    },
}

_RESERVED_SEGMENTS = {
    "about",
    "account",
    "accounts",
    "api",
    "browse",
    "charts",
    "discover",
    "embed",
    "explore",
    "feed",
    "help",
    "home",
    "i",
    "intent",
    "legal",
    "login",
    "logout",
    "music",
    "oauth",
    "p",
    "pages",
    "playlists",
    "privacy",
    "reel",
    "reels",
    "search",
    "settings",
    "share",
    "shorts",
    "signup",
    "streams",
    "terms",
    "upload",
    "watch",
    "you",
}


class SocialVerificationError(ValueError):
    """Structured domain error for Creator Eligibility V1.2 social verification."""

    def __init__(self, code: str, message: str, status_code: int = 400):
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code


def canonicalize_provider(provider: str) -> str:
    raw = (provider or "").strip().lower()
    canon = PROVIDER_ALIASES.get(raw)
    if not canon or canon not in SOCIAL_PROVIDER_CATALOG:
        raise SocialVerificationError("unsupported_provider", f"Unsupported social provider: {provider!r}", 400)
    return canon


def provider_oauth_configured(provider: str) -> bool:
    canon = canonicalize_provider(provider)
    env_keys = SOCIAL_PROVIDER_CATALOG[canon].get("oauth_env_keys") or ()
    if not env_keys:
        return False
    return all(bool((os.getenv(k) or "").strip()) for k in env_keys)


def missing_oauth_prerequisites() -> list[dict[str, Any]]:
    report = []
    for key, meta in SOCIAL_PROVIDER_CATALOG.items():
        env_keys = list(meta.get("oauth_env_keys") or ())
        configured = provider_oauth_configured(key)
        report.append(
            {
                "provider": key,
                "label": meta["label"],
                "oauth_configured": configured,
                "required_env_keys": env_keys,
                "ownership_challenge_supported": True,
            }
        )
    return report


def build_active_identity_key(provider: str, ext_id: str) -> str:
    """Return a UTF8MB4-index-safe (<=191 chars) deterministic active identity key."""
    canon = canonicalize_provider(provider)
    norm_id = (ext_id or "").strip().lower()
    raw_key = f"{canon}:{norm_id}"
    if len(raw_key) <= 191:
        return raw_key
    digest = hashlib.sha256(raw_key.encode("utf-8")).hexdigest()[:48]
    return f"{canon}:sha256:{digest}"


_PROVIDER_ALLOWED_POST_HOSTS: Dict[str, set[str]] = {
    "youtube": {"youtube.com", "music.youtube.com", "youtu.be"},
    "soundcloud": {"soundcloud.com"},
    "instagram": {"instagram.com"},
    "tiktok": {"tiktok.com", "vm.tiktok.com", "vt.tiktok.com"},
    "x": {"x.com", "twitter.com"},
    "spotify": {"open.spotify.com"},
    "mixcloud": {"mixcloud.com"},
    "facebook": {"facebook.com", "fb.com", "fb.watch"},
}


def validate_post_url_for_challenge(provider: str, claimed_handle: str, post_url: str) -> bool:
    """Verify post_url belongs to the claimed provider host (and author handle when URL encodes it).

    Returns True when the URL already binds the claimed author handle in host/path; False when the
    URL is valid for the provider domain but uses an opaque post ID (e.g., instagram.com/p/...,
    youtube.com/watch?v=..., fb.watch/...). Raises SocialVerificationError on mismatch or abuse.
    """
    canon = canonicalize_provider(provider)
    post = (post_url or "").strip()
    if not _is_safe_public_url(post):
        raise SocialVerificationError("invalid_post_url", "Post URL must be a public HTTP(S) URL.", 400)

    parsed = urlparse(post)
    host = (parsed.hostname or "").strip().lower().removeprefix("www.").removeprefix("m.").removeprefix("mobile.")
    parts = [p for p in parsed.path.split("/") if p]
    handle = (claimed_handle or "").strip().lower()

    if canon == "bandcamp":
        expected_host = f"{handle}.bandcamp.com"
        if host != expected_host:
            raise SocialVerificationError(
                "post_url_account_mismatch",
                f"Bandcamp proof URL must belong to {expected_host}.",
                400,
            )
        return True

    allowed_hosts = _PROVIDER_ALLOWED_POST_HOSTS.get(canon, set())
    if host not in allowed_hosts:
        raise SocialVerificationError(
            "post_url_provider_mismatch",
            f"Proof post URL host '{host}' does not match provider '{canon}'.",
            400,
        )

    if canon in {"soundcloud", "mixcloud", "x"}:
        if not parts or parts[0].strip().lstrip("@").lower() != handle:
            raise SocialVerificationError(
                "post_url_account_mismatch",
                f"Proof post URL must belong to your claimed {canon} account ({handle}).",
                400,
            )
        return True

    if canon == "tiktok":
        if parts and parts[0].startswith("@"):
            if parts[0].strip().lower() != handle:
                raise SocialVerificationError(
                    "post_url_account_mismatch",
                    f"TikTok post URL must belong to {handle}.",
                    400,
                )
            return True
        return False

    if canon == "youtube":
        if parts and parts[0].startswith("@"):
            if parts[0].strip().lower() != handle:
                raise SocialVerificationError(
                    "post_url_account_mismatch",
                    f"YouTube proof URL must belong to {handle}.",
                    400,
                )
            return True
        if len(parts) >= 2 and parts[0].lower() in {"channel", "c", "user"}:
            if f"{parts[0].lower()}:{parts[1].strip().lower()}" != handle:
                raise SocialVerificationError(
                    "post_url_account_mismatch",
                    "YouTube channel proof URL does not match the initiated channel.",
                    400,
                )
            return True
        return False

    if canon == "facebook":
        opaque_fb = {"watch", "share", "reel", "reels", "photo", "photo.php", "story.php", "permalink.php"}
        if host == "fb.watch" or not parts or parts[0].lower() in opaque_fb:
            return False
        if parts[0].strip().lower() != handle:
            raise SocialVerificationError(
                "post_url_account_mismatch",
                f"Facebook post URL must belong to page/profile '{handle}'.",
                400,
            )
        return True

    if canon == "spotify":
        if len(parts) >= 2 and f"{parts[0].lower()}:{parts[1].strip().lower()}" == handle:
            return True
        raise SocialVerificationError(
            "post_url_account_mismatch",
            "Spotify proof URL must match your claimed artist/user profile.",
            400,
        )

    return False


def _proof_mentions_claimed_author(claimed_handle: str, text: str) -> bool:
    """When verifying via opaque post URL (IG /p/, YT /watch, FB /share), require claimed handle/ID reference."""
    raw = (claimed_handle or "").strip().lower()
    bare = raw.split(":", 1)[-1].lstrip("@")
    if len(bare) < 2:
        return False
    low = (text or "").lower()
    return bare in low


def _is_safe_public_url(url: str) -> bool:
    try:
        from musicchain.security.upload_ownership_guard import _is_private_or_local_host
    except Exception:
        _is_private_or_local_host = None
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        return False
    host = (parsed.hostname or "").strip().lower()
    if not host or "." not in host:
        return False
    if _is_private_or_local_host is not None and _is_private_or_local_host(host):
        return False
    return True


def normalize_social_profile(provider: str, raw_url: str) -> Tuple[str, str]:
    """Return `(canonical_profile_url, normalized_external_id)` or raise SocialVerificationError."""
    canon = canonicalize_provider(provider)
    candidate = (raw_url or "").strip()
    if not candidate:
        raise SocialVerificationError("invalid_profile_url", "Profile URL is required.", 400)
    if "://" not in candidate:
        candidate = "https://" + candidate
    if not _is_safe_public_url(candidate):
        raise SocialVerificationError("invalid_profile_url", "Provide a valid public HTTPS profile URL.", 400)

    parsed = urlparse(candidate)
    host = (parsed.hostname or "").lower().removeprefix("www.").removeprefix("m.")
    parts = [p for p in parsed.path.split("/") if p]

    if canon == "youtube":
        if host not in {"youtube.com", "music.youtube.com"} or not parts:
            raise SocialVerificationError("invalid_profile_url", "Provide a valid YouTube channel or @handle URL.", 400)
        first = parts[0]
        if first.startswith("@") and len(first) > 1:
            handle = first.lower()
            return f"https://www.youtube.com/{handle}", handle
        if first.lower() in {"channel", "c", "user"} and len(parts) >= 2 and parts[1].strip():
            ext_id = f"{first.lower()}:{parts[1].strip().lower()}"
            return f"https://www.youtube.com/{first.lower()}/{parts[1].strip()}", ext_id
        raise SocialVerificationError("invalid_profile_url", "YouTube URL must be /@handle or /channel/<id>.", 400)

    if canon == "soundcloud":
        if host not in {"soundcloud.com"} or not parts or parts[0].lower() in _RESERVED_SEGMENTS:
            raise SocialVerificationError("invalid_profile_url", "Provide a valid SoundCloud artist profile URL.", 400)
        handle = parts[0].strip().lower()
        return f"https://soundcloud.com/{handle}", handle

    if canon == "instagram":
        if host not in {"instagram.com"} or not parts or parts[0].lower() in _RESERVED_SEGMENTS:
            raise SocialVerificationError("invalid_profile_url", "Provide a valid Instagram profile URL.", 400)
        handle = parts[0].strip().lstrip("@").lower()
        return f"https://www.instagram.com/{handle}", handle

    if canon == "tiktok":
        if host not in {"tiktok.com"} or not parts or not parts[0].startswith("@") or len(parts[0]) < 2:
            raise SocialVerificationError("invalid_profile_url", "TikTok URL must include /@handle.", 400)
        handle = parts[0].strip().lower()
        return f"https://www.tiktok.com/{handle}", handle

    if canon == "x":
        if host not in {"x.com", "twitter.com"} or not parts or parts[0].lower() in _RESERVED_SEGMENTS:
            raise SocialVerificationError("invalid_profile_url", "Provide a valid X / Twitter handle URL.", 400)
        handle = parts[0].strip().lstrip("@").lower()
        return f"https://x.com/{handle}", handle

    if canon == "spotify":
        if host not in {"open.spotify.com"} or len(parts) < 2 or parts[0].lower() not in {"artist", "user"}:
            raise SocialVerificationError(
                "invalid_profile_url", "Spotify URL must be open.spotify.com/artist/<id> or /user/<id>.", 400
            )
        kind = parts[0].lower()
        ident = parts[1].strip().lower()
        return f"https://open.spotify.com/{kind}/{ident}", f"{kind}:{ident}"

    if canon == "bandcamp":
        if not host.endswith(".bandcamp.com") or host in {"bandcamp.com", "www.bandcamp.com"}:
            raise SocialVerificationError("invalid_profile_url", "Provide a <artist>.bandcamp.com URL.", 400)
        sub = host[: -len(".bandcamp.com")].strip().lower()
        if not sub or "." in sub:
            raise SocialVerificationError("invalid_profile_url", "Invalid Bandcamp artist subdomain.", 400)
        return f"https://{sub}.bandcamp.com", sub

    if canon == "mixcloud":
        if host not in {"mixcloud.com"} or not parts or parts[0].lower() in _RESERVED_SEGMENTS:
            raise SocialVerificationError("invalid_profile_url", "Provide a valid Mixcloud profile URL.", 400)
        handle = parts[0].strip().lower()
        return f"https://www.mixcloud.com/{handle}", handle

    if canon == "facebook":
        if host not in {"facebook.com", "fb.com"} or not parts or parts[0].lower() in _RESERVED_SEGMENTS:
            raise SocialVerificationError("invalid_profile_url", "Provide a valid Facebook page/profile URL.", 400)
        handle = parts[0].strip().lower()
        return f"https://www.facebook.com/{handle}", handle

    raise SocialVerificationError("unsupported_provider", f"Unsupported provider: {canon}", 400)


def _encrypt_token_if_supported(raw_token: Optional[str]) -> Optional[str]:
    """Never store plaintext OAuth tokens; only encrypt if Fernet & explicit key are configured."""
    if not raw_token:
        return None
    key_raw = (os.getenv("MUSICCHAIN_OAUTH_ENCRYPTION_KEY") or "").strip()
    if not key_raw:
        return None
    try:
        from cryptography.fernet import Fernet  # type: ignore

        return Fernet(key_raw.encode("utf-8")).encrypt(raw_token.encode("utf-8")).decode("utf-8")
    except Exception:
        return None


def _audit(
    session,
    user_id: int,
    action: str,
    *,
    provider: Optional[str] = None,
    actor_user_id: Optional[int] = None,
    detail: Optional[dict] = None,
) -> None:
    safe_detail = dict(detail or {})
    for sensitive_key in ("access_token", "refresh_token", "token", "secret", "client_secret"):
        safe_detail.pop(sensitive_key, None)
    session.add(
        CreatorSocialAuditLogRow(
            user_id=int(user_id),
            provider=provider,
            action=action,
            actor_user_id=actor_user_id,
            detail_json=safe_detail,
            created_at=utc_now_naive(),
        )
    )


def _enforce_rate_limit(session, user_id: int, *, max_per_hour: Optional[int] = None) -> None:
    limit = int(max_per_hour if max_per_hour is not None else MAX_INITIATE_PER_HOUR)
    cutoff = utc_now_naive() - timedelta(hours=1)
    recent_count = (
        session.query(CreatorSocialAuditLogRow)
        .filter(
            CreatorSocialAuditLogRow.user_id == int(user_id),
            CreatorSocialAuditLogRow.action == "initiated",
            CreatorSocialAuditLogRow.created_at >= cutoff,
        )
        .count()
    )
    if recent_count >= limit:
        _audit(session, int(user_id), "rate_limited", detail={"attempts_last_hour": recent_count})
        session.commit()
        raise SocialVerificationError(
            "rate_limited",
            "Too many verification attempts in the last hour. Please wait and try again.",
            429,
        )


def _fetch_proof_text(profile_url: str, *, provider: str, post_url: str = "") -> str:
    try:
        from musicchain.identity.creator_identity import collect_social_proof_text

        return collect_social_proof_text(profile_url, platform=provider, post_url=post_url) or ""
    except Exception as exc:
        logger.warning("social proof fetch failed provider=%s url=%s: %s", provider, profile_url, exc)
        return ""


def _naive_dt(value):
    if value is None:
        return None
    if getattr(value, "tzinfo", None) is not None:
        return value.replace(tzinfo=None)
    return value


def _user_legacy_challenge_token(session, user_id: int) -> Optional[str]:
    """Return this user's own unique CreatorIdentityRow.challenge_token (MCI3-...), if present."""
    try:
        from musicchain.models.identity_chain_store import CreatorIdentityRow

        row = session.query(CreatorIdentityRow).filter_by(user_id=int(user_id)).first()
        tok = (getattr(row, "challenge_token", None) or "").strip()
        return tok or None
    except Exception:
        return None


def qualifies_legacy_proof_for_v12(
    session,
    user_id: int,
    proof_row,
    *,
    now=None,
) -> tuple[bool, Optional[dict[str, Any]], str]:
    """Validate whether a legacy CreatorIdentityProofRow satisfies strict V1.2 ownership, freshness, and binding."""
    now = now or utc_now_naive()
    if (getattr(proof_row, "proof_type", None) or "").lower() != "social":
        return False, None, "not_social_proof"
    if (getattr(proof_row, "status", None) or "").lower() != "verified":
        return False, None, "status_not_verified"

    verified_at = _naive_dt(getattr(proof_row, "verified_at", None))
    if verified_at is None:
        return False, None, "missing_verified_at"
    if verified_at <= now - timedelta(days=VERIFICATION_TTL_DAYS):
        return False, None, "legacy_proof_expired"
    if verified_at > now + timedelta(minutes=10):
        return False, None, "invalid_future_timestamp"

    raw_platform = (getattr(proof_row, "platform", None) or "").strip().lower()
    raw_url = (getattr(proof_row, "proof_url", None) or "").strip()
    if not raw_platform or not raw_url:
        return False, None, "missing_platform_or_url"

    meta = getattr(proof_row, "meta", None)
    if not isinstance(meta, dict):
        return False, None, "missing_ownership_evidence"
    if meta.get("self_asserted") is True:
        return False, None, "self_asserted_rejected"
    if not (meta.get("has_tag") is True and meta.get("has_token") is True):
        return False, None, "missing_challenge_marker_evidence"

    try:
        canon_provider = canonicalize_provider(raw_platform)
        canon_url, ext_id = normalize_social_profile(canon_provider, raw_url)
    except SocialVerificationError as exc:
        return False, None, exc.code

    post_url = (meta.get("post_url") or "").strip()
    if post_url:
        try:
            validate_post_url_for_challenge(canon_provider, ext_id, post_url)
        except SocialVerificationError as exc:
            return False, None, exc.code

    active_key = build_active_identity_key(canon_provider, ext_id)
    clash = (
        session.query(CreatorSocialVerificationRow)
        .filter(
            CreatorSocialVerificationRow.active_identity_key == active_key,
            CreatorSocialVerificationRow.user_id != int(user_id),
        )
        .first()
    )
    if clash is not None:
        return False, None, "duplicate_social_account"

    return (
        True,
        {
            "provider": canon_provider,
            "ext_id": ext_id,
            "profile_url": canon_url,
            "active_identity_key": active_key,
            "verified_at": verified_at,
            "expires_at": verified_at + timedelta(days=VERIFICATION_TTL_DAYS),
            "proof_reference": f"legacy_proof:{int(getattr(proof_row, 'id', 0) or 0)}",
        },
        "ok",
    )


def reconcile_legacy_identity_proofs(session, user_id: int, *, commit: bool = False) -> dict[str, Any]:
    """Promote strictly-qualifying legacy CreatorIdentityProofRow records into CreatorSocialVerificationRow.

    Never promotes unverified URLs, link-only entries, failed/expired rows, rows missing
    ownership evidence, duplicate cross-account handles, or accounts explicitly revoked more recently.
    """
    uid = int(user_id)
    now = utc_now_naive()
    result = {"reconciled": [], "skipped": []}
    try:
        from musicchain.models.identity_chain_store import CreatorIdentityProofRow

        proofs = (
            session.query(CreatorIdentityProofRow)
            .filter(
                CreatorIdentityProofRow.user_id == uid,
                CreatorIdentityProofRow.proof_type == "social",
                CreatorIdentityProofRow.status == "verified",
            )
            .order_by(CreatorIdentityProofRow.verified_at.desc())
            .all()
        )
    except Exception:
        return result

    if not proofs:
        return result

    existing_rows = (
        session.query(CreatorSocialVerificationRow)
        .filter(CreatorSocialVerificationRow.user_id == uid)
        .all()
    )
    by_provider = {r.provider: r for r in existing_rows}
    changed = False

    for proof in proofs:
        ok, payload, reason = qualifies_legacy_proof_for_v12(session, uid, proof, now=now)
        if not ok or payload is None:
            result["skipped"].append(
                {
                    "proof_id": getattr(proof, "id", None),
                    "platform": getattr(proof, "platform", None),
                    "reason": reason,
                }
            )
            continue

        prov = payload["provider"]
        existing = by_provider.get(prov)
        if existing is not None:
            if existing.is_currently_valid(now=now):
                continue
            revoked_or_updated = _naive_dt(existing.revoked_at) or _naive_dt(existing.updated_at)
            if existing.status in {"revoked", "expired"} and revoked_or_updated and revoked_or_updated >= payload["verified_at"]:
                result["skipped"].append({"proof_id": getattr(proof, "id", None), "platform": prov, "reason": existing.status})
                continue

        if existing is None:
            existing = CreatorSocialVerificationRow(user_id=uid, provider=prov)
            session.add(existing)
            by_provider[prov] = existing

        existing.provider_user_id = payload["ext_id"]
        existing.active_identity_key = payload["active_identity_key"]
        existing.profile_url = payload["profile_url"]
        existing.verification_method = "legacy_identity_challenge"
        existing.status = "verified"
        existing.ownership_confirmed = True
        existing.verified_at = payload["verified_at"]
        existing.expires_at = payload["expires_at"]
        existing.last_checked_at = now
        existing.revoked_at = None
        existing.revoked_reason = None
        existing.proof_reference = payload["proof_reference"]
        try:
            session.flush()
            changed = True
            result["reconciled"].append(prov)
            _audit(
                session,
                uid,
                "legacy_reconciled",
                provider=prov,
                detail={"proof_reference": payload["proof_reference"]},
            )
        except IntegrityError:
            session.rollback()
            result["skipped"].append({"proof_id": getattr(proof, "id", None), "platform": prov, "reason": "duplicate_social_account"})

    if changed and commit:
        session.commit()
    elif changed:
        session.flush()
    return result


def sync_verified_proof_to_v12(
    session,
    *,
    user_id: int,
    proof_row,
    raw_platform: str = "",
) -> Optional[CreatorSocialVerificationRow]:
    """Immediately promote a freshly server-verified CreatorIdentityProofRow into CreatorSocialVerificationRow."""
    ok, payload, reason = qualifies_legacy_proof_for_v12(session, int(user_id), proof_row)
    if not ok or payload is None:
        if reason == "duplicate_social_account":
            raise SocialVerificationError(
                "duplicate_social_account",
                "This social account is already verified on another MusicChain creator profile.",
                409,
            )
        return None
    record = _activate_verified_social_row(
        session,
        user_id=int(user_id),
        provider=payload["provider"],
        ext_id=payload["ext_id"],
        profile_url=payload["profile_url"],
        method="legacy_identity_challenge",
        proof_reference=payload["proof_reference"],
        now=payload["verified_at"],
    )
    _audit(
        session,
        int(user_id),
        "verified",
        provider=payload["provider"],
        actor_user_id=int(user_id),
        detail={"source": "creator_identity_panel", "proof_reference": payload["proof_reference"], "raw_platform": raw_platform},
    )
    session.flush()
    return record


def _sync_v12_state_to_identity_chain(
    session,
    *,
    user_id: int,
    provider: str,
    verified: bool,
    profile_url: str = "",
    proof_reference: str = "",
    now=None,
) -> None:
    """Keep legacy CreatorIdentityProofRow + CreatorIdentityRow consistent without altering Identity Pressure math."""
    now = now or utc_now_naive()
    try:
        from blockchain_models import Track, TransactionModel, User
        from musicchain.identity.creator_identity import recompute_identity
        from musicchain.models.identity_chain_store import (
            CreatorAttestationRow,
            CreatorIdentityClaimRow,
            CreatorIdentityProofRow,
            CreatorIdentityRow,
        )
    except Exception:
        return

    match_platforms = {"x", "twitter"} if provider == "x" else {provider}
    try:
        rows = (
            session.query(CreatorIdentityProofRow)
            .filter(
                CreatorIdentityProofRow.user_id == int(user_id),
                CreatorIdentityProofRow.proof_type == "social",
            )
            .all()
        )
        matched_rows = [r for r in rows if (r.platform or "").strip().lower() in match_platforms]
        if verified:
            target = matched_rows[0] if matched_rows else None
            if target is None and profile_url:
                target = CreatorIdentityProofRow(
                    user_id=int(user_id),
                    proof_type="social",
                    proof_url=profile_url,
                    platform=provider,
                )
                session.add(target)
            if target is not None:
                target.status = "verified"
                target.verified_at = now
                existing_meta = dict(target.meta) if isinstance(target.meta, dict) else {}
                existing_meta.update({"has_tag": True, "has_token": True, "synced_from_v12": proof_reference or True})
                target.meta = existing_meta
        else:
            for r in matched_rows:
                r.status = "revoked"
                r.verified_at = None
                existing_meta = dict(r.meta) if isinstance(r.meta, dict) else {}
                existing_meta["revoked_from_v12_at"] = now.isoformat()
                r.meta = existing_meta

        ident_exists = session.query(CreatorIdentityRow).filter_by(user_id=int(user_id)).first()
        if ident_exists is not None:
            models = {
                "User": User,
                "Track": Track,
                "TransactionModel": TransactionModel,
                "CreatorIdentityRow": CreatorIdentityRow,
                "CreatorIdentityClaimRow": CreatorIdentityClaimRow,
                "CreatorIdentityProofRow": CreatorIdentityProofRow,
                "CreatorAttestationRow": CreatorAttestationRow,
            }
            recompute_identity(session, int(user_id), models)
        session.flush()
    except Exception:
        pass


def revalidate_user_socials(
    session,
    user_id: int,
    *,
    recheck_fn: Optional[Callable[[CreatorSocialVerificationRow], bool]] = None,
    commit: bool = False,
) -> list[CreatorSocialVerificationRow]:
    """Reconcile qualified legacy proofs, expire past-due rows, and optionally run ownership re-validation."""
    reconcile_legacy_identity_proofs(session, int(user_id), commit=False)
    now = utc_now_naive()
    rows = (
        session.query(CreatorSocialVerificationRow)
        .filter(CreatorSocialVerificationRow.user_id == int(user_id))
        .all()
    )
    changed = False
    for row in rows:
        if row.status == "verified":
            if row.expires_at is None or row.expires_at <= now:
                row.status = "expired"
                row.ownership_confirmed = False
                row.active_identity_key = None
                row.last_checked_at = now
                changed = True
                _audit(session, int(user_id), "expired", provider=row.provider, detail={"row_id": row.id})
                _sync_v12_state_to_identity_chain(
                    session,
                    user_id=int(user_id),
                    provider=row.provider,
                    verified=False,
                    now=now,
                )
            elif recheck_fn is not None:
                row.last_checked_at = now
                changed = True
                if not recheck_fn(row):
                    row.status = "revoked"
                    row.ownership_confirmed = False
                    row.active_identity_key = None
                    row.revoked_at = now
                    row.revoked_reason = "revalidation_failed"
                    _audit(
                        session,
                        int(user_id),
                        "revoked",
                        provider=row.provider,
                        detail={"reason": "revalidation_failed"},
                    )
                    _sync_v12_state_to_identity_chain(
                        session,
                        user_id=int(user_id),
                        provider=row.provider,
                        verified=False,
                        now=now,
                    )
    if changed and commit:
        session.commit()
    elif changed:
        session.flush()
    return rows


def list_user_social_verifications(session, user_id: int) -> dict[str, Any]:
    rows = revalidate_user_socials(session, int(user_id), commit=True)
    by_provider = {r.provider: r for r in rows}
    valid_providers = sorted(r.provider for r in rows if r.is_currently_valid())

    providers_view = []
    for key, meta in SOCIAL_PROVIDER_CATALOG.items():
        existing = by_provider.get(key)
        entry = {
            "provider": key,
            "label": meta["label"],
            "placeholder": meta["placeholder"],
            "oauth_configured": provider_oauth_configured(key),
            "status": existing.to_public_dict()["status"] if existing else "unverified",
            "verification": existing.to_public_dict() if existing else None,
        }
        providers_view.append(entry)

    return {
        "verified_count": len(valid_providers),
        "required_count": 3,
        "valid_providers": valid_providers,
        "providers": providers_view,
        "oauth_prerequisites": missing_oauth_prerequisites(),
    }


def initiate_social_verification(
    session,
    user,
    *,
    provider: str,
    profile_url: str = "",
    method: str = "ownership_challenge",
    max_per_hour: Optional[int] = None,
) -> dict[str, Any]:
    """Create a single-use expiring verification challenge (never self-asserts ownership)."""
    canon_provider = canonicalize_provider(provider)
    meth = (method or "ownership_challenge").strip().lower()
    if meth not in {"ownership_challenge", "oauth"}:
        raise SocialVerificationError("invalid_method", "Unsupported verification method.", 400)

    _enforce_rate_limit(session, int(user.id), max_per_hour=max_per_hour)

    if meth == "oauth" and not provider_oauth_configured(canon_provider):
        env_keys = SOCIAL_PROVIDER_CATALOG[canon_provider]["oauth_env_keys"]
        raise SocialVerificationError(
            "oauth_provider_not_configured",
            f"OAuth for {SOCIAL_PROVIDER_CATALOG[canon_provider]['label']} is not configured "
            f"(missing env: {', '.join(env_keys) or 'none'}). Use ownership challenge instead.",
            400,
        )

    if meth == "ownership_challenge":
        canon_url, ext_id = normalize_social_profile(canon_provider, profile_url)
        active_key = build_active_identity_key(canon_provider, ext_id)
        clash = (
            session.query(CreatorSocialVerificationRow)
            .filter(
                CreatorSocialVerificationRow.active_identity_key == active_key,
                CreatorSocialVerificationRow.user_id != int(user.id),
            )
            .first()
        )
        if clash is not None:
            _audit(
                session,
                int(user.id),
                "duplicate_blocked",
                provider=canon_provider,
                detail={"external_id_hash": hashlib.sha256(active_key.encode("utf-8")).hexdigest()[:16]},
            )
            session.commit()
            raise SocialVerificationError(
                "duplicate_social_account",
                "This social account is already verified on another MusicChain creator profile.",
                409,
            )
    else:
        canon_url = f"oauth://{canon_provider}/pending"
        ext_id = None

    now = utc_now_naive()
    challenge_id = secrets.token_hex(16)
    challenge_code = f"MC3-SOC-{secrets.token_hex(6).upper()}"
    expires_at = now + timedelta(minutes=CHALLENGE_TTL_MINUTES)

    row = CreatorSocialChallengeRow(
        challenge_id=challenge_id,
        user_id=int(user.id),
        provider=canon_provider,
        method=meth,
        profile_url=canon_url,
        claimed_handle=ext_id,
        challenge_code=challenge_code,
        status="pending",
        expires_at=expires_at,
        created_at=now,
    )
    session.add(row)
    _audit(
        session,
        int(user.id),
        "initiated",
        provider=canon_provider,
        actor_user_id=int(user.id),
        detail={"method": meth, "challenge_id": challenge_id, "profile_url": canon_url},
    )
    session.commit()

    instructions = (
        f"Add '#MusicChainVerify {challenge_code}' to your public {SOCIAL_PROVIDER_CATALOG[canon_provider]['label']} "
        f"bio or a public post, then submit verification before {expires_at.isoformat()}Z."
        if meth == "ownership_challenge"
        else f"Complete {SOCIAL_PROVIDER_CATALOG[canon_provider]['label']} OAuth callback with state={challenge_id}."
    )
    return {
        "challenge_id": challenge_id,
        "provider": canon_provider,
        "method": meth,
        "profile_url": canon_url,
        "claimed_handle": ext_id,
        "challenge_code": challenge_code,
        "expires_at": expires_at.isoformat(),
        "instructions": instructions,
    }


def _activate_verified_social_row(
    session,
    *,
    user_id: int,
    provider: str,
    ext_id: str,
    profile_url: str,
    method: str,
    proof_reference: str,
    now,
    raw_access_token: Optional[str] = None,
) -> CreatorSocialVerificationRow:
    active_key = build_active_identity_key(provider, ext_id)
    expires_at = now + timedelta(days=VERIFICATION_TTL_DAYS)

    existing_other = (
        session.query(CreatorSocialVerificationRow)
        .filter(
            CreatorSocialVerificationRow.active_identity_key == active_key,
            CreatorSocialVerificationRow.user_id != int(user_id),
        )
        .first()
    )
    if existing_other is not None:
        _audit(
            session,
            int(user_id),
            "duplicate_blocked",
            provider=provider,
            detail={"external_id_hash": hashlib.sha256(active_key.encode("utf-8")).hexdigest()[:16]},
        )
        session.commit()
        raise SocialVerificationError(
            "duplicate_social_account",
            "This social account is already verified for another MusicChain creator.",
            409,
        )

    record = (
        session.query(CreatorSocialVerificationRow)
        .filter_by(user_id=int(user_id), provider=provider)
        .first()
    )
    if record is None:
        record = CreatorSocialVerificationRow(user_id=int(user_id), provider=provider)
        session.add(record)

    record.provider_user_id = ext_id
    record.active_identity_key = active_key
    record.profile_url = profile_url
    record.verification_method = method
    record.status = "verified"
    record.ownership_confirmed = True
    record.verified_at = now
    record.expires_at = expires_at
    record.last_checked_at = now
    record.revoked_at = None
    record.revoked_reason = None
    record.proof_reference = proof_reference
    enc = _encrypt_token_if_supported(raw_access_token)
    if enc is not None:
        record.encrypted_token_blob = enc

    try:
        session.flush()
    except IntegrityError as exc:
        session.rollback()
        _audit(
            session,
            int(user_id),
            "duplicate_blocked",
            provider=provider,
            detail={"integrity_conflict": True},
        )
        session.commit()
        raise SocialVerificationError(
            "duplicate_social_account",
            "This social account is already linked to another creator account.",
            409,
        ) from exc

    return record


def confirm_social_verification(
    session,
    user,
    *,
    challenge_id: str,
    post_url: str = "",
    verifier_fn: Optional[Callable[[str, str, str], str]] = None,
    oauth_identity: Optional[dict[str, Any]] = None,
) -> dict[str, Any]:
    """Validate challenge proof or OAuth identity server-side (single-use, anti-replay)."""
    now = utc_now_naive()
    cid = (challenge_id or "").strip()
    if not cid:
        raise SocialVerificationError("challenge_not_found", "challenge_id is required.", 400)

    challenge = (
        session.query(CreatorSocialChallengeRow)
        .filter_by(challenge_id=cid, user_id=int(user.id))
        .first()
    )
    if challenge is None:
        raise SocialVerificationError("challenge_not_found", "Verification challenge not found.", 404)

    if challenge.status == "consumed":
        _audit(
            session,
            int(user.id),
            "replayed",
            provider=challenge.provider,
            detail={"challenge_id": cid},
        )
        session.commit()
        raise SocialVerificationError("challenge_already_used", "Verification challenge was already used.", 409)

    if challenge.status != "pending" or challenge.expires_at <= now:
        if challenge.status == "pending":
            challenge.status = "expired"
        _audit(
            session,
            int(user.id),
            "expired",
            provider=challenge.provider,
            detail={"challenge_id": cid},
        )
        session.commit()
        raise SocialVerificationError("challenge_expired", "Verification challenge has expired.", 410)

    post = (post_url or "").strip()
    post_binds_author_in_url = True
    if post:
        post_binds_author_in_url = validate_post_url_for_challenge(
            challenge.provider,
            challenge.claimed_handle or "",
            post,
        )

    if challenge.method == "oauth":
        if not provider_oauth_configured(challenge.provider):
            raise SocialVerificationError(
                "oauth_provider_not_configured",
                f"OAuth for {challenge.provider} is not configured.",
                400,
            )
        if not isinstance(oauth_identity, dict) or not (oauth_identity.get("provider_user_id") or "").strip():
            raise SocialVerificationError("oauth_identity_missing", "Verified provider user ID missing.", 400)
        ext_id = str(oauth_identity["provider_user_id"]).strip().lower()
        canon_url = str(oauth_identity.get("profile_url") or challenge.profile_url).strip()
        raw_token = oauth_identity.get("access_token")
    else:
        ext_id = (challenge.claimed_handle or "").strip().lower()
        if not ext_id:
            raise SocialVerificationError("invalid_challenge", "Challenge lacks canonical handle.", 400)
        if verifier_fn is not None:
            haystack = verifier_fn(challenge.profile_url, challenge.provider, post) or ""
        else:
            haystack = _fetch_proof_text(challenge.profile_url, provider=challenge.provider, post_url=post)
        upper_text = haystack.upper()
        legacy_token = _user_legacy_challenge_token(session, int(user.id))
        has_v12_code = challenge.challenge_code.upper() in upper_text
        has_legacy_code = bool(legacy_token and legacy_token.upper() in upper_text)
        has_code = has_v12_code or has_legacy_code
        has_tag = bool(re.search(r"#?MUSICCHAINVERIFY\b", upper_text))
        author_confirmed = (
            verifier_fn is not None
            or not post
            or post_binds_author_in_url
            or _proof_mentions_claimed_author(ext_id, haystack)
        )
        if not (has_code and has_tag and author_confirmed):
            challenge.status = "failed"
            _audit(
                session,
                int(user.id),
                "failed",
                provider=challenge.provider,
                detail={
                    "challenge_id": cid,
                    "has_code": has_code,
                    "has_tag": has_tag,
                    "author_confirmed": author_confirmed,
                },
            )
            session.commit()
            if has_code and has_tag and not author_confirmed:
                raise SocialVerificationError(
                    "post_url_account_mismatch",
                    "The post proof did not confirm ownership by the claimed social handle.",
                    422,
                )
            raise SocialVerificationError(
                "proof_not_found",
                f"Challenge '#MusicChainVerify {challenge.challenge_code}' was not found on the public profile/post.",
                422,
            )
        canon_url = challenge.profile_url
        raw_token = None

    challenge.status = "consumed"
    challenge.consumed_at = now
    record = _activate_verified_social_row(
        session,
        user_id=int(user.id),
        provider=challenge.provider,
        ext_id=ext_id,
        profile_url=canon_url,
        method=challenge.method,
        proof_reference=cid,
        now=now,
        raw_access_token=raw_token,
    )
    _sync_v12_state_to_identity_chain(
        session,
        user_id=int(user.id),
        provider=challenge.provider,
        verified=True,
        profile_url=canon_url,
        proof_reference=cid,
        now=now,
    )
    _audit(
        session,
        int(user.id),
        "verified",
        provider=challenge.provider,
        actor_user_id=int(user.id),
        detail={
            "challenge_id": cid,
            "method": challenge.method,
            "verification_id": record.id,
            "token_variant": "v12" if (challenge.method == "oauth" or has_v12_code) else "legacy_mci3",
        },
    )
    session.commit()
    return {
        "verified": True,
        "verification": record.to_public_dict(now=now),
        "summary": list_user_social_verifications(session, int(user.id)),
    }


def revoke_social_verification(
    session,
    user,
    *,
    provider: str,
    reason: str = "user_disconnected",
    actor_user_id: Optional[int] = None,
) -> dict[str, Any]:
    canon = canonicalize_provider(provider)
    reconcile_legacy_identity_proofs(session, int(user.id), commit=False)
    now = utc_now_naive()
    row = (
        session.query(CreatorSocialVerificationRow)
        .filter_by(user_id=int(user.id), provider=canon)
        .first()
    )
    if row is None:
        raise SocialVerificationError("verification_not_found", f"No verification found for {canon}.", 404)

    row.status = "revoked"
    row.ownership_confirmed = False
    row.active_identity_key = None
    row.revoked_at = now
    row.revoked_reason = (reason or "user_disconnected")[:255]
    row.encrypted_token_blob = None
    _sync_v12_state_to_identity_chain(
        session,
        user_id=int(user.id),
        provider=canon,
        verified=False,
        now=now,
    )
    _audit(
        session,
        int(user.id),
        "revoked",
        provider=canon,
        actor_user_id=actor_user_id if actor_user_id is not None else int(user.id),
        detail={"reason": row.revoked_reason},
    )
    session.commit()
    return {
        "revoked": True,
        "verification": row.to_public_dict(now=now),
        "summary": list_user_social_verifications(session, int(user.id)),
    }
