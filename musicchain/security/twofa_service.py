"""Two-Factor Authentication (TOTP, Email-OTP, Recovery Codes) with rate limiting."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import secrets
import time
from typing import Optional

import pyotp

from musicchain.security.session_security import bump_user_session_version

EMAIL_OTP_TTL_SECONDS = 600  # 10 minutes
EMAIL_OTP_MAX_ATTEMPTS = 5
EMAIL_OTP_LOCKOUT_SECONDS = 900  # 15 minutes
EMAIL_OTP_SEND_COOLDOWN_SECONDS = 45
RECOVERY_CODE_COUNT = 8


def _utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _hash_secret(value: str, salt: str) -> str:
    return hashlib.sha256(f"{salt}:{value}".encode("utf-8")).hexdigest()


def _meta(user) -> dict:
    raw = getattr(user, "role_in_music_industry", None)
    return dict(raw) if isinstance(raw, dict) else {}


def _save_meta(user, meta: dict) -> None:
    from sqlalchemy.orm.attributes import flag_modified

    user.role_in_music_industry = dict(meta)
    try:
        flag_modified(user, "role_in_music_industry")
    except Exception:
        pass


@dataclass
class TwoFAResult:
    ok: bool
    status_code: int = 200
    error: str = ""
    message: str = ""
    data: Optional[dict] = None


def get_twofa_status(user) -> dict:
    meta = _meta(user)
    recovery_hashes = meta.get("twofa_recovery_hashes") or []
    return {
        "totp_enabled": bool(getattr(user, "twofa_enabled", False) and getattr(user, "twofa_secret", None)),
        "email_otp_enabled": bool(meta.get("email_otp_enabled", False)),
        "preferred_method": meta.get("twofa_preferred_method")
        or ("totp" if getattr(user, "twofa_enabled", False) else ("email" if meta.get("email_otp_enabled") else "none")),
        "recovery_codes_remaining": len(recovery_hashes),
        "phone_verified": bool(getattr(user, "phone_verified", False)),
        "email_verified": bool(getattr(user, "is_verified", False) or getattr(user, "email_verified", False)),
    }


def start_totp_setup(db_session, user) -> TwoFAResult:
    if getattr(user, "twofa_enabled", False) and getattr(user, "twofa_secret", None):
        return TwoFAResult(
            ok=False,
            status_code=409,
            error="TOTP is already enabled. Disable or re-authenticate before rotating secret.",
        )
    if not getattr(user, "twofa_secret", None):
        user.twofa_secret = pyotp.random_base32()
        db_session.flush()
    uri = pyotp.totp.TOTP(user.twofa_secret).provisioning_uri(
        name=getattr(user, "email", None) or getattr(user, "username", "user"),
        issuer_name="MusicChain",
    )
    return TwoFAResult(
        ok=True,
        message="TOTP setup initialized.",
        data={"secret": user.twofa_secret, "provisioning_uri": uri},
    )


def confirm_totp_setup(db_session, user, otp_code: str) -> TwoFAResult:
    if not getattr(user, "twofa_secret", None):
        return TwoFAResult(ok=False, status_code=400, error="TOTP setup has not been started.")
    if not user.verify_otp(otp_code, require_enabled=False):
        return TwoFAResult(ok=False, status_code=400, error="Invalid TOTP verification code.")

    user.twofa_enabled = True
    meta = _meta(user)
    meta["twofa_preferred_method"] = "totp"
    plain_codes, hashed_codes = _generate_recovery_codes_internal()
    meta["twofa_recovery_hashes"] = hashed_codes
    _save_meta(user, meta)
    bump_user_session_version(user, db_session)
    return TwoFAResult(
        ok=True,
        message="TOTP 2FA enabled.",
        data={"recovery_codes": plain_codes, "status": get_twofa_status(user)},
    )


def disable_totp(db_session, user, *, password: str = "", otp_code: str = "") -> TwoFAResult:
    """Disable TOTP only after re-authentication via password or valid TOTP/recovery code."""
    reauth_ok = False
    if password and hasattr(user, "check_password") and user.check_password(password):
        reauth_ok = True
    elif otp_code and getattr(user, "twofa_enabled", False) and user.verify_otp(otp_code, require_enabled=True):
        reauth_ok = True
    elif otp_code and verify_and_consume_recovery_code(db_session, user, otp_code):
        reauth_ok = True

    if not reauth_ok:
        return TwoFAResult(ok=False, status_code=403, error="Re-authentication required to disable 2FA.")

    user.twofa_enabled = False
    user.twofa_secret = None
    meta = _meta(user)
    meta.pop("twofa_recovery_hashes", None)
    if meta.get("twofa_preferred_method") == "totp":
        meta["twofa_preferred_method"] = "email" if meta.get("email_otp_enabled") else "none"
    _save_meta(user, meta)
    bump_user_session_version(user, db_session)
    return TwoFAResult(ok=True, message="TOTP 2FA disabled.", data={"status": get_twofa_status(user)})


def set_email_otp_enabled(db_session, user, *, enabled: bool, password: str = "", otp_code: str = "") -> TwoFAResult:
    reauth_ok = False
    if password and hasattr(user, "check_password") and user.check_password(password):
        reauth_ok = True
    elif otp_code and getattr(user, "twofa_enabled", False) and user.verify_otp(otp_code, require_enabled=True):
        reauth_ok = True
    if not reauth_ok:
        return TwoFAResult(ok=False, status_code=403, error="Re-authentication required to change 2FA settings.")

    meta = _meta(user)
    meta["email_otp_enabled"] = bool(enabled)
    if enabled and not getattr(user, "twofa_enabled", False):
        meta["twofa_preferred_method"] = "email"
    elif not enabled and meta.get("twofa_preferred_method") == "email":
        meta["twofa_preferred_method"] = "totp" if getattr(user, "twofa_enabled", False) else "none"
    _save_meta(user, meta)
    bump_user_session_version(user, db_session)
    return TwoFAResult(ok=True, message="Email-OTP setting updated.", data={"status": get_twofa_status(user)})


def issue_email_otp(db_session, user, *, purpose: str = "login") -> tuple[Optional[str], TwoFAResult]:
    """Issue a rate-limited 6-digit Email-OTP. Never logs the plaintext code."""
    meta = _meta(user)
    now = _utcnow()
    lock_until_raw = meta.get("email_otp_locked_until")
    if lock_until_raw:
        try:
            if datetime.fromisoformat(lock_until_raw) > now:
                return None, TwoFAResult(ok=False, status_code=429, error="Too many failed attempts. Try again later.")
        except ValueError:
            pass

    last_sent_raw = meta.get("email_otp_last_sent_at")
    if last_sent_raw:
        try:
            if (now - datetime.fromisoformat(last_sent_raw)).total_seconds() < EMAIL_OTP_SEND_COOLDOWN_SECONDS:
                return None, TwoFAResult(ok=False, status_code=429, error="Please wait before requesting another code.")
        except ValueError:
            pass

    code = "".join(secrets.choice("0123456789") for _ in range(6))
    salt = secrets.token_hex(8)
    meta["email_otp_challenge"] = {
        "purpose": purpose,
        "salt": salt,
        "hash": _hash_secret(code, salt),
        "expires_at": (now + timedelta(seconds=EMAIL_OTP_TTL_SECONDS)).isoformat(),
        "attempts": 0,
    }
    meta["email_otp_last_sent_at"] = now.isoformat()
    _save_meta(user, meta)
    db_session.flush()
    return code, TwoFAResult(ok=True, message="Email verification code generated.")


def verify_email_otp(db_session, user, code: str, *, purpose: str = "login") -> TwoFAResult:
    meta = _meta(user)
    now = _utcnow()
    lock_until_raw = meta.get("email_otp_locked_until")
    if lock_until_raw:
        try:
            if datetime.fromisoformat(lock_until_raw) > now:
                return TwoFAResult(ok=False, status_code=429, error="Too many failed attempts. Try again later.")
        except ValueError:
            pass

    challenge = meta.get("email_otp_challenge")
    if not isinstance(challenge, dict) or challenge.get("purpose") != purpose:
        return TwoFAResult(ok=False, status_code=400, error="No active email verification challenge.")

    try:
        expires_at = datetime.fromisoformat(str(challenge.get("expires_at") or ""))
    except ValueError:
        meta.pop("email_otp_challenge", None)
        _save_meta(user, meta)
        return TwoFAResult(ok=False, status_code=400, error="Email verification code expired.")

    if expires_at < now:
        meta.pop("email_otp_challenge", None)
        _save_meta(user, meta)
        return TwoFAResult(ok=False, status_code=400, error="Email verification code expired.")

    cleaned = (code or "").strip()
    expected_hash = str(challenge.get("hash") or "")
    actual_hash = _hash_secret(cleaned, str(challenge.get("salt") or ""))
    if not cleaned or not hmac.compare_digest(actual_hash, expected_hash):
        attempts = int(challenge.get("attempts") or 0) + 1
        if attempts >= EMAIL_OTP_MAX_ATTEMPTS:
            meta.pop("email_otp_challenge", None)
            meta["email_otp_locked_until"] = (now + timedelta(seconds=EMAIL_OTP_LOCKOUT_SECONDS)).isoformat()
            _save_meta(user, meta)
            return TwoFAResult(ok=False, status_code=429, error="Too many failed attempts. Locked for 15 minutes.")
        challenge["attempts"] = attempts
        meta["email_otp_challenge"] = challenge
        _save_meta(user, meta)
        return TwoFAResult(ok=False, status_code=400, error="Invalid email verification code.")

    meta.pop("email_otp_challenge", None)
    meta.pop("email_otp_locked_until", None)
    _save_meta(user, meta)
    db_session.flush()
    return TwoFAResult(ok=True, message="Email OTP verified.")


def _generate_recovery_codes_internal() -> tuple[list[str], list[dict]]:
    plain: list[str] = []
    hashed: list[dict] = []
    for _ in range(RECOVERY_CODE_COUNT):
        code = f"{secrets.token_hex(2).upper()}-{secrets.token_hex(2).upper()}"
        salt = secrets.token_hex(6)
        plain.append(code)
        hashed.append({"salt": salt, "hash": _hash_secret(code, salt)})
    return plain, hashed


def regenerate_recovery_codes(db_session, user, *, password: str = "", otp_code: str = "") -> TwoFAResult:
    reauth_ok = False
    if password and hasattr(user, "check_password") and user.check_password(password):
        reauth_ok = True
    elif otp_code and getattr(user, "twofa_enabled", False) and user.verify_otp(otp_code, require_enabled=True):
        reauth_ok = True
    if not reauth_ok:
        return TwoFAResult(ok=False, status_code=403, error="Re-authentication required.")

    plain, hashed = _generate_recovery_codes_internal()
    meta = _meta(user)
    meta["twofa_recovery_hashes"] = hashed
    _save_meta(user, meta)
    db_session.flush()
    return TwoFAResult(ok=True, message="Recovery codes regenerated.", data={"recovery_codes": plain})


def verify_and_consume_recovery_code(db_session, user, code: str) -> bool:
    cleaned = (code or "").strip().upper()
    if not cleaned:
        return False
    meta = _meta(user)
    entries = list(meta.get("twofa_recovery_hashes") or [])
    for idx, item in enumerate(entries):
        salt = str(item.get("salt") or "")
        expected = str(item.get("hash") or "")
        if salt and expected and hmac.compare_digest(_hash_secret(cleaned, salt), expected):
            entries.pop(idx)
            meta["twofa_recovery_hashes"] = entries
            _save_meta(user, meta)
            db_session.flush()
            return True
    return False


TOTP_MAX_ATTEMPTS = 5
TOTP_LOCKOUT_SECONDS = 900  # 15 minutes
PHONE_OTP_MAX_ATTEMPTS = 5
PHONE_OTP_LOCKOUT_SECONDS = 900  # 15 minutes
PHONE_OTP_SEND_COOLDOWN_SECONDS = 45


def verify_user_totp_with_replay_protection(
    db_session,
    user,
    otp_code: str,
    *,
    window: int = 1,
    require_enabled: bool = True,
) -> TwoFAResult:
    """Verify TOTP with constant-time comparison, 5-attempt lockout, and step replay cache."""
    if require_enabled and not getattr(user, "twofa_enabled", False):
        return TwoFAResult(ok=True, message="TOTP not enabled.")
    secret = getattr(user, "twofa_secret", None)
    if not secret:
        return TwoFAResult(ok=False, status_code=401, error="2FA is not configured.")

    meta = _meta(user)
    now = _utcnow()
    lock_until_raw = meta.get("twofa_locked_until")
    if lock_until_raw:
        try:
            if datetime.fromisoformat(lock_until_raw) > now:
                return TwoFAResult(ok=False, status_code=429, error="Too many failed 2FA attempts. Try again later.")
        except ValueError:
            pass

    cleaned = (otp_code or "").strip()
    if not cleaned:
        return TwoFAResult(ok=False, status_code=400, error="2FA code required.")

    totp = pyotp.TOTP(secret)
    now_ts = int(time.time())
    current_step = now_ts // 30
    matched_step = None
    for offset in range(-window, window + 1):
        candidate_step = current_step + offset
        expected = totp.at(candidate_step * 30)
        if hmac.compare_digest(str(expected), cleaned):
            matched_step = candidate_step
            break

    if matched_step is None:
        attempts = int(meta.get("twofa_failed_attempts") or 0) + 1
        if attempts >= TOTP_MAX_ATTEMPTS:
            meta["twofa_failed_attempts"] = 0
            meta["twofa_locked_until"] = (now + timedelta(seconds=TOTP_LOCKOUT_SECONDS)).isoformat()
            _save_meta(user, meta)
            db_session.flush()
            return TwoFAResult(ok=False, status_code=429, error="Too many failed 2FA attempts. Locked for 15 minutes.")
        meta["twofa_failed_attempts"] = attempts
        _save_meta(user, meta)
        db_session.flush()
        return TwoFAResult(ok=False, status_code=401, error="Invalid 2FA code.")

    last_step = meta.get("last_totp_used_step")
    last_hash = str(meta.get("last_totp_used_hash") or "")
    code_hash = hashlib.sha256(cleaned.encode("utf-8")).hexdigest()
    if last_step is not None and int(last_step) == int(matched_step) and hmac.compare_digest(last_hash, code_hash):
        return TwoFAResult(ok=False, status_code=401, error="2FA code already used. Wait for the next code.")

    meta["twofa_failed_attempts"] = 0
    meta.pop("twofa_locked_until", None)
    meta["last_totp_used_step"] = int(matched_step)
    meta["last_totp_used_hash"] = code_hash
    _save_meta(user, meta)
    db_session.flush()
    return TwoFAResult(ok=True, message="2FA verified.")


def verify_login_second_factor(
    db_session,
    user,
    *,
    otp: str = "",
    email_otp: str = "",
    recovery_code: str = "",
) -> TwoFAResult:
    """Enforce TOTP, Email-OTP, or Recovery Code across all login entrypoints."""
    meta = _meta(user)
    totp_enabled = bool(getattr(user, "twofa_enabled", False) and getattr(user, "twofa_secret", None))
    email_otp_enabled = bool(meta.get("email_otp_enabled", False))
    if not totp_enabled and not email_otp_enabled:
        return TwoFAResult(ok=True, message="No second factor required.")

    cleaned_recovery = (recovery_code or "").strip()
    if cleaned_recovery and verify_and_consume_recovery_code(db_session, user, cleaned_recovery):
        return TwoFAResult(ok=True, message="Recovery code accepted.")

    cleaned_otp = (otp or "").strip()
    # Allow submitting a recovery code in the generic otp field as fallback
    if cleaned_otp and "-" in cleaned_otp and verify_and_consume_recovery_code(db_session, user, cleaned_otp):
        return TwoFAResult(ok=True, message="Recovery code accepted.")

    if totp_enabled:
        if not cleaned_otp:
            return TwoFAResult(
                ok=False,
                status_code=403,
                error="2FA code required",
                data={"requires_2fa": True, "methods": ["totp", "recovery"]},
            )
        return verify_user_totp_with_replay_protection(db_session, user, cleaned_otp, window=1, require_enabled=True)

    # Email-OTP is enabled (without TOTP)
    cleaned_email_otp = (email_otp or cleaned_otp or "").strip()
    if not cleaned_email_otp:
        return TwoFAResult(
            ok=False,
            status_code=403,
            error="Email verification code required",
            data={"requires_2fa": True, "requires_email_otp": True, "methods": ["email_otp"]},
        )
    res = verify_email_otp(db_session, user, cleaned_email_otp, purpose="login")
    if not res.ok:
        return TwoFAResult(
            ok=False,
            status_code=401 if res.status_code == 400 else res.status_code,
            error=res.error,
            data={"requires_2fa": True, "requires_email_otp": True},
        )
    return res


def can_send_phone_otp(user) -> TwoFAResult:
    """Enforce send cooldown and lockout before issuing a new phone OTP."""
    meta = _meta(user)
    now = _utcnow()
    lock_until_raw = meta.get("phone_otp_locked_until")
    if lock_until_raw:
        try:
            if datetime.fromisoformat(lock_until_raw) > now:
                return TwoFAResult(ok=False, status_code=429, error="Too many failed verification attempts. Try again later.")
        except ValueError:
            pass

    last_sent = getattr(user, "phone_verification_sent_at", None)
    if last_sent and (now - last_sent).total_seconds() < PHONE_OTP_SEND_COOLDOWN_SECONDS:
        return TwoFAResult(ok=False, status_code=429, error="Please wait before requesting another verification code.")
    return TwoFAResult(ok=True)


def check_and_record_phone_otp_attempt(db_session, user, code: str) -> TwoFAResult:
    """Verify phone OTP with constant-time compare, 5-attempt lockout, and expiry check."""
    meta = _meta(user)
    now = _utcnow()
    lock_until_raw = meta.get("phone_otp_locked_until")
    if lock_until_raw:
        try:
            if datetime.fromisoformat(lock_until_raw) > now:
                return TwoFAResult(ok=False, status_code=429, error="Too many failed attempts. Try again later.")
        except ValueError:
            pass

    expires = getattr(user, "phone_verification_expires_at", None)
    if expires and expires < now:
        return TwoFAResult(ok=False, status_code=400, error="Verification code expired. Please request a new one.")

    cleaned = (code or "").strip()
    expected = str(getattr(user, "phone_verification_code", "") or "").strip()
    if not cleaned or not expected or not hmac.compare_digest(expected, cleaned):
        attempts = int(meta.get("phone_otp_attempts") or 0) + 1
        if attempts >= PHONE_OTP_MAX_ATTEMPTS:
            meta["phone_otp_attempts"] = 0
            meta["phone_otp_locked_until"] = (now + timedelta(seconds=PHONE_OTP_LOCKOUT_SECONDS)).isoformat()
            user.phone_verification_code = None
            user.phone_verification_expires_at = None
            _save_meta(user, meta)
            db_session.flush()
            return TwoFAResult(ok=False, status_code=429, error="Too many failed attempts. Locked for 15 minutes.")
        meta["phone_otp_attempts"] = attempts
        _save_meta(user, meta)
        db_session.flush()
        return TwoFAResult(ok=False, status_code=400, error="Invalid verification code. Please check and try again.")

    meta["phone_otp_attempts"] = 0
    meta.pop("phone_otp_locked_until", None)
    _save_meta(user, meta)
    db_session.flush()
    return TwoFAResult(ok=True, message="Phone code verified.")
