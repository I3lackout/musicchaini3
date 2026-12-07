"""
Authentication routes module
Handles login, signup, password management, and user authentication functionality
"""

from flask import Blueprint, render_template, request, redirect, url_for, flash, session, make_response, jsonify, current_app
from flask_login import login_user, logout_user, current_user, login_required
from werkzeug.security import check_password_hash
from flask_mail import Message
from itsdangerous import URLSafeTimedSerializer, SignatureExpired, BadSignature
import pyotp
import io
import base64
import hmac
import re
import secrets
from datetime import datetime, timezone, timedelta

from extensions import db, mail, csrf
from blockchain_models import User, Track
from sqlalchemy import func
from forms import SignupForm, LoginForm, ResendVerificationForm
from routes.helpers.mail_delivery import dispatch_email


def utc_now_naive():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def safe_commit(session=None):
    target = session or db.session
    try:
        target.commit()
        return True
    except Exception:
        target.rollback()
        return False

# Create blueprint
auth_bp = Blueprint('auth', __name__)
phone_auth_bp = Blueprint('phone_auth', __name__)

# ---- Helper Functions ----
def _clear_remember_cookie(response):
    """Delete Flask-Login remember cookie using the same flags used when set."""
    name = current_app.config.get("REMEMBER_COOKIE_NAME", "remember_token")
    path = current_app.config.get("REMEMBER_COOKIE_PATH", "/")
    domain = current_app.config.get("REMEMBER_COOKIE_DOMAIN")
    secure = current_app.config.get("REMEMBER_COOKIE_SECURE", False)
    samesite = current_app.config.get("REMEMBER_COOKIE_SAMESITE")
    try:
        response.delete_cookie(
            name,
            path=path,
            domain=domain,
            secure=secure,
            samesite=samesite,
        )
    except TypeError:
        response.delete_cookie(name, path=path, domain=domain)
    response.delete_cookie(name, path="/")
    return response


def perform_logout():
    """Fully end the authenticated session (Flask-Login + remember cookie + DB token + session_version)."""
    from musicchain.security.session_security import (
        bump_user_session_version,
        clear_authenticated_session_keys,
    )

    user_id = current_user.id if getattr(current_user, "is_authenticated", False) else None

    logout_user()

    clear_authenticated_session_keys(session)
    session.clear()
    session.modified = True

    if user_id:
        try:
            user = db.session.get(User, user_id)
            if user is not None:
                bump_user_session_version(user, db.session)
                safe_commit(db.session)
        except Exception as exc:
            current_app.logger.warning("logout session_version bump failed: %s", exc)
            try:
                db.session.rollback()
            except Exception:
                pass

    flash("You have been logged out.", "info")
    response = make_response(redirect(url_for("auth.login", logged_out=1)))
    return _clear_remember_cookie(response)


def generate_verification_token(user):
    serializer = URLSafeTimedSerializer(current_app.config['SECRET_KEY'])
    return serializer.dumps(user.email, salt="email-confirm")

def confirm_verification_token(token, expiration=3600):
    serializer = URLSafeTimedSerializer(current_app.config['SECRET_KEY'])
    try:
        email = serializer.loads(token, salt="email-confirm", max_age=expiration)
        return email
    except SignatureExpired:
        return "expired"
    except BadSignature:
        return "invalid"

def _mail_sender():
    from routes.helpers.mail_delivery import formatted_mail_sender

    return formatted_mail_sender(
        current_app.config.get("MAIL_DEFAULT_SENDER", "noreply@musicchaini3.com")
    )


def _dispatch_email(app, msg, *, recipient, kind, sync=False):
    """Send mail; return True on success. Web routes should use sync=False."""
    return dispatch_email(app, mail, msg, recipient=recipient, kind=kind, sync=sync)


def _build_verification_message(user):
    token = generate_verification_token(user)
    user.verification_token = token
    user.verification_sent_at = utc_now_naive()
    if not safe_commit(db.session):
        current_app.logger.warning(
            "Verification token commit failed for user %s", user.id
        )

    confirm_url = url_for("auth.verify_email", token=token, _external=True)
    return Message(
        subject="Confirm Your MusicChain Email",
        sender=_mail_sender(),
        recipients=[user.email],
        body=f"""
Hi {user.username},

Welcome to MusicChain! Please confirm your email by clicking the link below:

{confirm_url}

If you did not sign up, you can safely ignore this email.

Thanks,
The MusicChain-iThree Team
""",
    )


def send_verification_email(user, *, sync=False):
    """Send verification email. Use sync=True for resend so failures surface to the user."""
    from musicchain.security.signup_guard import should_send_verification_email

    if not should_send_verification_email(user):
        current_app.logger.warning(
            "Skipped verification email for junk-bot username=%s email=%s",
            getattr(user, "username", ""),
            getattr(user, "email", ""),
        )
        return True

    app = current_app._get_current_object()
    try:
        msg = _build_verification_message(user)
    except Exception:
        current_app.logger.exception(
            "Failed to build verification email for %s", user.email
        )
        return False

    if current_app.config.get("MAIL_SUPPRESS_SEND"):
        current_app.logger.warning(
            "MAIL_SUPPRESS_SEND is enabled; verification email to %s was not sent",
            user.email,
        )
        return False

    return _dispatch_email(
        app,
        msg,
        recipient=user.email,
        kind="verification",
        sync=sync,
    )


def send_password_reset_email(user, reset_url, *, sync=False):
    if current_app.config.get("MAIL_SUPPRESS_SEND"):
        current_app.logger.warning(
            "MAIL_SUPPRESS_SEND is enabled; password reset email to %s was not sent",
            user.email,
        )
        return False

    username = user.username or "there"
    html = f"""\
<p>Hi {username},</p>
<p>We received a request to reset your MusicChain password.</p>
<p><a href="{reset_url}">Reset your password</a></p>
<p>Or copy this link into your browser:<br>{reset_url}</p>
<p>This link expires in 30 minutes. If you did not request a reset, ignore this email.</p>
<p>— MusicChain i3</p>
"""
    msg = Message(
        subject="MusicChain password reset",
        sender=_mail_sender(),
        recipients=[user.email],
        body=f"""Hi {username},

Reset your MusicChain password using this link (expires in 30 minutes):
{reset_url}

If you did not request this, ignore this email.
""",
        html=html,
    )
    app = current_app._get_current_object()
    return _dispatch_email(
        app,
        msg,
        recipient=user.email,
        kind="password-reset",
        sync=sync,
    )


def get_reset_token(user_id, expires_sec=1800):
    from musicchain.security.session_security import issue_password_reset_token

    return issue_password_reset_token(
        user_id,
        current_app.config["SECRET_KEY"],
        db.session,
        User,
    )

def verify_reset_token(token, max_age=1800):
    from musicchain.security.session_security import verify_password_reset_token

    return verify_password_reset_token(
        token,
        current_app.config["SECRET_KEY"],
        db.session,
        User,
        max_age=max_age,
    )

def verify_totp_code(secret, token, window=1):
    """Verify TOTP code with window"""
    totp = pyotp.TOTP(secret)
    return totp.verify(token, valid_window=window)

def get_platform_stats():
    """Get platform statistics for login page"""
    from routes.helpers.presence_helpers import get_online_users_count

    try:
        total_tracks = db.session.query(func.count(Track.id)).scalar() or 0
    except Exception:
        total_tracks = 0
    try:
        total_users = User.query.count()
    except Exception:
        try:
            db.session.rollback()
        except Exception:
            pass
        total_users = 0
    try:
        active_users = get_online_users_count(minutes=15)
    except Exception:
        active_users = 0
    return {
        "total_users": total_users,
        "active_users": active_users,
        "total_tracks": total_tracks,
    }


def _find_user_by_email(email: str):
    """Load user for login; retry once after rollback on green-thread pool glitches."""
    from sqlalchemy.exc import DBAPIError, OperationalError

    last_exc = None
    for attempt in range(2):
        try:
            return User.query.filter_by(email=email).first()
        except (OperationalError, DBAPIError, RuntimeError) as exc:
            last_exc = exc
            try:
                db.session.rollback()
            except Exception:
                pass
            err = str(exc).lower()
            if attempt == 0 and (
                "un-acquired lock" in err
                or "lost connection" in err
                or "gone away" in err
            ):
                continue
            raise
    if last_exc:
        raise last_exc
    return None


def _normalize_identity(value):
    if value is None:
        return ""
    return str(value).strip()


def _normalize_phone(raw: str) -> str:
    """Normalize phone numbers to international standard format."""
    s = (raw or "").strip()
    if not s:
        return ""
    digits = re.sub(r"[^\d+]", "", s)
    if digits.startswith("+"):
        return digits
    if digits.startswith("00"):
        return "+" + digits[2:]
    if digits.startswith("0") and len(digits) >= 10:
        return "+49" + digits[1:]
    return "+" + digits if digits else ""


def _find_user_by_identity(identifier):
    """Resolve a login by email, username, or phone number."""
    value = _normalize_identity(identifier)
    if not value:
        return None

    if "@" in value:
        user = _find_user_by_email(value)
        if user:
            return user

    user = User.query.filter_by(username=value).first()
    if user:
        return user

    # Phone number lookups
    norm_phone = _normalize_phone(value)
    clean_digits = re.sub(r"[^\d]", "", value)
    phone_candidates = {v for v in [value, norm_phone, clean_digits, f"+{clean_digits}"] if v}

    for phone_field in ("phone_number", "phone", "mobile", "mobile_number"):
        if hasattr(User, phone_field):
            for candidate in phone_candidates:
                try:
                    user = User.query.filter(getattr(User, phone_field) == candidate).first()
                    if user:
                        return user
                except Exception:
                    continue
    return None

def _normalize_role_meta(role):
    """Normalize role metadata"""
    return {'role': role or 'user'}

def _wants_json_response(req):
    """True when the client expects a JSON body (AJAX login form)."""
    if req.is_json:
        return True
    content_type = (req.headers.get("Content-Type") or "").lower()
    if content_type.startswith("application/json"):
        return True
    if req.headers.get("X-CSRFToken") or req.headers.get("X-Requested-With") == "XMLHttpRequest":
        return True
    return req.get_json(silent=True) is not None


def _sanitize_username(raw: str) -> str:
    s = re.sub(r"[^\w]", "", (raw or ""), flags=re.ASCII)[:25]
    if len(s) < 3:
        s = (s + "mcuser")[:25]
    return s or "mcuser"


def _allocate_username(preferred: str, email: str) -> str:
    base = _sanitize_username(preferred) or _sanitize_username((email or "").split("@")[0])
    if len(base) < 3:
        base = (base + "mc")[:25]
    if not User.query.filter_by(username=base).first():
        return base
    for i in range(2, 9999):
        candidate = f"{base}{i}"[:25]
        if len(candidate) < 3:
            candidate = f"u{candidate}"[:25]
        if not User.query.filter_by(username=candidate).first():
            return candidate
    raise ValueError("Could not allocate a unique username")


def _signup_email_conflict(email: str):
    existing = User.query.filter_by(email=email).first()
    if not existing:
        return None
    if existing.is_deleted and existing.deleted_at:
        days_since_deletion = (utc_now_naive() - existing.deleted_at).days
        if days_since_deletion < 13:
            return (
                f"This email was recently deleted ({days_since_deletion} days ago). "
                f"For security, wait {13 - days_since_deletion} more days before reusing it."
            )
        return (
            "This email was previously deleted but can now be reused. "
            "You'll need to choose a different username."
        )
    return "Email already exists. Please choose a different email."


def _signup_username_conflict(username: str):
    existing = User.query.filter_by(username=username).first()
    if not existing:
        return None
    if existing.is_deleted:
        return (
            "This username belonged to a previously deleted account and cannot be reused. "
            "Please choose a different username."
        )
    return "Username already exists. Please choose a different username."


def register_new_user(*, username, email, password, referral_code="", signup_via=None):
    """Create an unverified user. Returns (user, error_message)."""
    from musicchain.continuity.filters import is_junk_username

    email = (email or "").strip()
    username = _sanitize_username(username)
    password = password or ""

    if is_junk_username(username):
        return None, "__SIGNUP_SILENT_BLOCK__"

    if not email or "@" not in email:
        return None, "A valid email address is required."
    if len(password) < 6:
        return None, "Password must be at least 6 characters."
    if len(username) < 3:
        username = _allocate_username(username, email)

    email_err = _signup_email_conflict(email)
    if email_err:
        return None, email_err
    username_err = _signup_username_conflict(username)
    if username_err:
        return None, username_err

    meta = _normalize_role_meta(None)
    if referral_code:
        meta["referrer_code"] = referral_code
    if signup_via:
        meta["signup_via"] = signup_via

    new_user = User(
        username=username,
        email=email,
        profile_picture_path=None,
        is_verified=False,
        role_in_music_industry=meta,
    )
    new_user.set_password(password)
    db.session.add(new_user)
    try:
        if not safe_commit(db.session):
            return None, "Could not create account. Please try again."
        from routes.network.seed_node_routes import register_invitation_from_signup

        register_invitation_from_signup(new_user, referral_code)
        if not (referral_code or "").strip():
            try:
                from musicchain.continuity.invite_prompt import seed_invite_window_from_signup

                seed_invite_window_from_signup(new_user)
                safe_commit(db.session)
            except Exception as exc:
                current_app.logger.debug("New-user invite window skipped: %s", exc)
        return new_user, None
    except Exception as exc:
        db.session.rollback()
        current_app.logger.exception("Error during signup for email '%s': %s", email, exc)
        return None, "An error occurred. Please try again."


def flashmsg(message, category):
    """Flash message helper"""
    flash(message, category)


def _signup_success_message():
    return "✅ Signup successful! A verification email has been sent."


def _signup_success_redirect():
    flashmsg(_signup_success_message(), "success")
    return redirect(url_for("auth.login"))


def _guard_web_signup(username, email):
    from musicchain.security.signup_guard import (
        assess_signup_attempt,
        log_blocked_signup,
    )

    verdict = assess_signup_attempt(
        username=username,
        email=email,
        signup_via="web",
        form=request.form,
        session=session,
        require_js_cookie=True,
        cookies=request.cookies,
    )
    if verdict.allowed:
        return None
    log_blocked_signup(verdict, email=email, username=username)
    if verdict.silent_ok:
        return _signup_success_redirect()
    flashmsg(verdict.reason or "Could not create account. Please try again.", "danger")
    return "blocked"


def _guard_api_signup(username, email, signup_via):
    from musicchain.security.signup_guard import (
        assess_signup_attempt,
        log_blocked_signup,
    )

    verdict = assess_signup_attempt(
        username=username,
        email=email,
        signup_via=signup_via,
    )
    if verdict.allowed:
        return None
    log_blocked_signup(verdict, email=email, username=username)
    if verdict.silent_ok:
        return {
            "success": True,
            "message": "Account created. Check your email for the verification link.",
            "email_sent": True,
        }
    return {"error": verdict.reason or "Signup blocked.", "message": verdict.reason or "Signup blocked."}


@auth_bp.route('/signup', methods=['GET', 'POST'])
def signup():
    from musicchain.security.signup_guard import mark_signup_form_opened

    title = "MusicChain - SignUp"
    user = current_user if current_user.is_authenticated else None
    user_status = session.get('user_status')
    referral_code = (request.args.get('ref') or request.form.get('referral_code') or "").strip()

    form = SignupForm()

    if user:
        from routes.utils.mobile_api import safe_internal_next_url

        return redirect(safe_internal_next_url(request.args.get("next"), default="/dashboard"))

    if form.validate_on_submit():
        blocked = _guard_web_signup(form.username.data, form.email.data)
        if blocked is not None:
            if blocked == "blocked":
                return render_template(
                    'signup.html',
                    title=title,
                    user=user,
                    user_status=user_status,
                    form=form,
                    referral_code=referral_code,
                )
            return blocked

        new_user, signup_error = register_new_user(
            username=form.username.data,
            email=form.email.data,
            password=form.password.data,
            referral_code=referral_code,
            signup_via="web",
        )
        if signup_error == "__SIGNUP_SILENT_BLOCK__":
            return _signup_success_redirect()
        if signup_error:
            flashmsg(signup_error, "danger")
            return render_template(
                'signup.html',
                title=title,
                user=user,
                user_status=user_status,
                form=form,
                referral_code=referral_code,
            )

        if send_verification_email(new_user, sync=True):
            flashmsg(_signup_success_message(), "success")
        else:
            flashmsg(
                "Account created, but we could not send the verification email right now. "
                "Use Resend verification on the login page or try again later.",
                "warning",
            )
        return redirect(url_for('auth.login'))

    # GET request or invalid form
    mark_signup_form_opened(session)
    return render_template('signup.html', title=title, user=user, user_status=user_status, form=form, referral_code=referral_code)


@phone_auth_bp.route('/api/signup', methods=['POST'])
@auth_bp.route('/api/signup', methods=['POST'])
@csrf.exempt
def api_signup():
    """Native mobile signup — creates account and sends verification email immediately."""
    from routes.utils.mobile_api import is_mobile_api_request

    data = request.get_json(silent=True) or {}
    email = (data.get("email") or "").strip()
    password = data.get("password") or ""
    display_name = (data.get("name") or data.get("username") or "").strip()
    referral_code = (data.get("referral_code") or data.get("ref") or "").strip()
    raw_phone = (data.get("phone") or data.get("phone_number") or "").strip()

    if not email or not password:
        return jsonify({"error": "Email and password are required."}), 400

    normalized_phone = None
    if raw_phone:
        normalized_phone = _normalize_phone(raw_phone)
        existing_phone = _find_user_by_identity(normalized_phone)
        if existing_phone:
            return jsonify({
                "error": "This phone number is already registered. You can log in directly with your phone!",
                "message": "This phone number is already registered. You can log in directly with your phone!",
            }), 409

    username = _allocate_username(display_name, email)

    signup_via = "mobile_app" if is_mobile_api_request() else "api"
    guard_result = _guard_api_signup(username, email, signup_via)
    if guard_result is not None:
        if guard_result.get("success"):
            return jsonify(guard_result), 201
        status = 429 if "rate" in (guard_result.get("error") or "").lower() else 400
        return jsonify(guard_result), status

    new_user, signup_error = register_new_user(
        username=username,
        email=email,
        password=password,
        referral_code=referral_code,
        signup_via=signup_via,
    )
    if signup_error:
        if signup_error == "__SIGNUP_SILENT_BLOCK__":
            return jsonify(
                {
                    "success": True,
                    "message": "Account created. Check your email for the verification link.",
                    "email_sent": True,
                }
            ), 201
        status = 409 if "already exists" in signup_error.lower() else 400
        return jsonify({"error": signup_error, "message": signup_error}), status

    if normalized_phone and new_user:
        new_user.phone_number = normalized_phone
        new_user.phone_verified = False
        safe_commit(db.session)

    email_sent = send_verification_email(new_user, sync=True)
    if email_sent:
        message = "Account created. Check your email for the verification link (or log in via phone code)."
    else:
        message = (
            "Account created, but we could not send the verification email right now. "
            "Use Resend verification or Log In via Phone on the login screen."
        )

    return jsonify(
        {
            "success": True,
            "message": message,
            "email_sent": email_sent,
            "email": new_user.email,
            "username": new_user.username,
            "phone_number": getattr(new_user, "phone_number", None),
        }
    ), 201

def _login_user_payload(user):
    avatar_path = getattr(user, "profile_picture_path", None)
    return {
        "id": user.id,
        "username": user.username,
        "email": user.email,
        "profile_picture_path": avatar_path,
        "avatar": avatar_path,
        "phone_number": getattr(user, "phone_number", None),
    }


def _login_success_response(wants_json, dashboard_url="/dashboard", user=None):
    if wants_json:
        payload = {
            "message": "Login successful",
            "redirect": dashboard_url,
        }
        if user is not None:
            payload["user"] = _login_user_payload(user)
        from routes.utils.mobile_api import attach_session_cookie_to_json
        return attach_session_cookie_to_json(payload, 200)
    flash("✅ Login successful!", "success")
    return redirect(dashboard_url)


@phone_auth_bp.route('/api/auth/phone/send-code', methods=['POST'])
@auth_bp.route('/api/auth/phone/send-code', methods=['POST'])
@csrf.exempt
def phone_send_verification_code():
    """Send a 6-digit verification code to a phone number for passwordless join/login."""
    data = request.get_json(silent=True) or request.form.to_dict() or {}
    raw_phone = (data.get('phone') or data.get('phone_number') or "").strip()
    if not raw_phone:
        return jsonify({"ok": False, "error": "Phone number is required."}), 400

    phone = _normalize_phone(raw_phone)
    digits_only = re.sub(r"[^\d]", "", phone)
    if len(digits_only) < 7:
        return jsonify({"ok": False, "error": "Invalid phone number format. Please include country code, e.g. +49..."}), 400

    user = _find_user_by_identity(phone)
    created_new = False

    if not user:
        # Create a new account for this phone (registration via phone)
        suffix = digits_only[-4:] if len(digits_only) >= 4 else secrets.token_hex(2)
        preferred_name = (data.get('name') or data.get('username') or "").strip()
        base_username = preferred_name if preferred_name else f"User_{suffix}"
        username = _allocate_username(base_username, f"phone_{digits_only}@musicchaini3.local")
        email = f"phone_{digits_only}@phone.musicchaini3.com"
        temp_pw = secrets.token_urlsafe(16)
        user, err = register_new_user(
            username=username,
            email=email,
            password=temp_pw,
            referral_code=(data.get('referral_code') or "").strip() or None,
            signup_via="mobile_phone",
        )
        if err or not user:
            return jsonify({"ok": False, "error": err or "Failed to create account"}), 400
        user.phone_number = phone
        user.phone_verified = False
        created_new = True

    # Generate 6-digit code
    code = ''.join(secrets.choice('0123456789') for _ in range(6))
    user.phone_number = phone
    from musicchain.security.twofa_service import can_send_phone_otp
    from routes.helpers.sms_delivery import send_phone_verification_code

    send_gate = can_send_phone_otp(user)
    if not send_gate.ok:
        return jsonify({"ok": False, "error": send_gate.error}), send_gate.status_code

    user.phone_verification_code = code
    user.phone_verification_sent_at = datetime.utcnow()
    user.phone_verification_expires_at = datetime.utcnow() + timedelta(minutes=15)
    safe_commit(db.session)

    delivery = send_phone_verification_code(user, phone, code)
    channels = delivery.get("channels", [])
    if not channels:
        return jsonify({
            "ok": False,
            "error": "SMS/Telegram delivery is unavailable. Please configure an SMS provider or verify Telegram.",
            "channels": [],
        }), 503

    return jsonify({
        "ok": True,
        "message": f"Verification code sent via {' & '.join(channels)}!",
        "channels": channels,
        "is_new_user": created_new,
    })


@phone_auth_bp.route('/api/auth/phone/verify-code', methods=['POST'])
@auth_bp.route('/api/auth/phone/verify-code', methods=['POST'])
@csrf.exempt
def phone_verify_and_login():
    """Verify phone code and log user into mobile app."""
    data = request.get_json(silent=True) or request.form.to_dict() or {}
    raw_phone = (data.get('phone') or data.get('phone_number') or "").strip()
    code = (data.get('code') or data.get('verification_code') or "").strip()

    if not raw_phone or not code:
        return jsonify({"ok": False, "error": "Phone number and verification code are required."}), 400

    phone = _normalize_phone(raw_phone)
    user = _find_user_by_identity(phone)

    if not user:
        return jsonify({"ok": False, "error": "No account found for this phone number."}), 404

    from musicchain.security.twofa_service import (
        check_and_record_phone_otp_attempt,
        issue_email_otp,
        verify_login_second_factor,
    )

    phone_res = check_and_record_phone_otp_attempt(db.session, user, code)
    if not phone_res.ok:
        safe_commit(db.session)
        return jsonify({"ok": False, "error": phone_res.error}), phone_res.status_code

    from musicchain.security.i3_guardian import enforce_guardian_or_fail_closed

    guardian_dec = enforce_guardian_or_fail_closed(db.session, user_id=int(user.id), scope="account")
    if not guardian_dec.allowed:
        return jsonify({"ok": False, "error": f"Account restricted by I3 Guardian: {guardian_dec.reason}"}), 403

    otp = (data.get('otp') or '').strip()
    email_otp = (data.get('email_otp') or '').strip()
    recovery_code = (data.get('recovery_code') or '').strip()
    twofa_res = verify_login_second_factor(
        db.session,
        user,
        otp=otp,
        email_otp=email_otp,
        recovery_code=recovery_code,
    )
    if not twofa_res.ok:
        if twofa_res.data and twofa_res.data.get("requires_email_otp") and getattr(user, "email", None):
            session["pending_email_otp_user_id"] = user.id
            em_code, em_res = issue_email_otp(db.session, user, purpose="login")
            if em_res.ok and em_code:
                msg = Message(subject="MusicChain Verification Code", recipients=[user.email])
                msg.body = f"Your MusicChain verification code is: {em_code} (valid for 10 minutes)."
                _dispatch_email(current_app._get_current_object(), msg, recipient=user.email, kind="2fa_email_otp", sync=True)
        safe_commit(db.session)
        return jsonify({"ok": False, "error": twofa_res.error, **(twofa_res.data or {"requires_2fa": True})}), twofa_res.status_code

    # Verification successful!
    user.phone_verified = True
    user.is_verified = True
    user.phone_verification_code = None
    user.phone_verification_expires_at = None
    safe_commit(db.session)

    from musicchain.security.session_security import start_clean_authenticated_session

    start_clean_authenticated_session(user, session, remember=True)

    try:
        from routes.network.seed_node_routes import on_user_session_activity
        on_user_session_activity(user)
    except Exception:
        pass

    try:
        dashboard_url = url_for('dashboard')
    except Exception:
        try:
            dashboard_url = url_for('index')
        except Exception:
            try:
                dashboard_url = url_for('main.index')
            except Exception:
                dashboard_url = "/dashboard"
    return _login_success_response(True, dashboard_url, user=user)


@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    form = LoginForm()
    title = "Login"
    user_status = session.get('user_status')
    wants_json = _wants_json_response(request) if request.method == 'POST' else False

    try:
        dashboard_url = url_for('main.dashboard')
    except Exception:
        dashboard_url = "/dashboard"

    # Redirect if already logged in (unless user just logged out and cookie is stale)
    if current_user.is_authenticated and not request.args.get("logged_out"):
        if request.method == 'POST' and wants_json:
            return _login_success_response(wants_json, dashboard_url, user=current_user)
        return redirect(dashboard_url)

    if request.method == 'POST':
        try:
            data = request.get_json(silent=True) or request.form.to_dict()

            if not data:
                if wants_json:
                    return jsonify({"message": "Invalid request format"}), 400
                flash("Invalid request format.", "danger")
                return redirect(url_for('auth.login'))

            identifier = (data.get('email') or data.get('identifier') or data.get('phone') or data.get('username') or "").strip()
            password = data.get('password') or ""
            otp = (data.get('otp') or "").strip()

            user = _find_user_by_identity(identifier)
            if not user or not user.check_password(password):
                try:
                    from security_waf import handle_login_failure
                    handle_login_failure()
                except Exception:
                    pass
                if wants_json:
                    return jsonify({"message": "Invalid email/phone or password"}), 401
                flash("⚠️ Invalid Email/Phone or Password", "danger")
                return redirect(url_for('auth.login'))

            if not user.is_verified:
                if getattr(user, 'phone_verified', False):
                    user.is_verified = True
                    safe_commit(db.session)
                else:
                    if wants_json:
                        return jsonify({
                            "message": "Verify your email or phone before signing in.",
                            "error": "email_not_verified",
                        }), 403
                    flash("⚠️ Your account is not verified.", "warning")
                    return redirect(url_for('auth.login'))

            try:
                node_state = (getattr(user, "economic_node_state", None) or "").strip().lower()
            except Exception:
                node_state = ""
            if not user.is_active and node_state == "soft_disabled":
                msg = (
                    "Your account is temporarily disabled because it was never activated. "
                    "Reactivate to claim your starter credits and join the economic graph."
                )
                if wants_json:
                    return jsonify({
                        "message": msg,
                        "error": "soft_disabled",
                        "reactivate_url": url_for("auth.reactivate_account", _external=False),
                    }), 403
                flash(msg, "warning")
                return redirect(url_for("auth.reactivate_account"))

            from musicchain.security.i3_guardian import enforce_guardian_or_fail_closed

            guardian_dec = enforce_guardian_or_fail_closed(db.session, user_id=int(user.id), scope="account")
            if not guardian_dec.allowed:
                msg = f"Account restricted by I3 Guardian: {guardian_dec.reason}"
                if wants_json:
                    return jsonify({"message": msg, "error": "guardian_restricted"}), 403
                flash(f"⚠️ {msg}", "danger")
                return redirect(url_for("auth.login"))

            # --- 2FA check (TOTP, Email-OTP, or Recovery Code) ---
            from musicchain.security.twofa_service import issue_email_otp, verify_login_second_factor

            email_otp = (data.get("email_otp") if request.is_json else request.form.get("email_otp")) or ""
            recovery_code = (data.get("recovery_code") if request.is_json else request.form.get("recovery_code")) or ""
            twofa_res = verify_login_second_factor(
                db.session,
                user,
                otp=otp,
                email_otp=str(email_otp).strip(),
                recovery_code=str(recovery_code).strip(),
            )
            if not twofa_res.ok:
                if twofa_res.data and twofa_res.data.get("requires_email_otp") and getattr(user, "email", None):
                    session["pending_email_otp_user_id"] = user.id
                    em_code, em_res = issue_email_otp(db.session, user, purpose="login")
                    if em_res.ok and em_code:
                        msg = Message(subject="MusicChain Verification Code", recipients=[user.email])
                        msg.body = f"Your MusicChain verification code is: {em_code} (valid for 10 minutes)."
                        _dispatch_email(current_app._get_current_object(), msg, recipient=user.email, kind="2fa_email_otp", sync=True)
                safe_commit(db.session)
                if wants_json:
                    return jsonify({"message": twofa_res.error, **(twofa_res.data or {})}), twofa_res.status_code
                flash(f"⚠️ {twofa_res.error}", "warning")
                return redirect(url_for('auth.login'))

            # --- success ---
            from musicchain.security.session_security import start_clean_authenticated_session

            start_clean_authenticated_session(user, session, remember=True)
            try:
                from musicchain.i18n.site_locale import mark_lang_login_toast

                mark_lang_login_toast(session)
            except Exception:
                pass

            try:
                now = utc_now_naive()
                user.last_login = now
                user.last_seen = now
                if not safe_commit(db.session):
                    current_app.logger.warning(
                        "Login succeeded but last_login commit failed for %s",
                        identifier,
                    )
            except Exception as exc:
                current_app.logger.warning(
                    "Login succeeded but last_login update failed for %s: %s",
                    identifier,
                    exc,
                )
                try:
                    db.session.rollback()
                except Exception:
                    pass

            try:
                from routes.network.seed_node_routes import on_user_session_activity

                on_user_session_activity(user)
            except Exception as exc:
                current_app.logger.debug("Seed-node login check: %s", exc)

            return _login_success_response(wants_json, dashboard_url, user=user)
        except Exception as exc:
            current_app.logger.exception("Login error for %s: %s", request.form.get('email') or request.form.get('identifier') or request.form.get('phone'), exc)
            try:
                db.session.rollback()
            except Exception:
                pass
            err_text = str(exc).lower()
            if "economic_node" in err_text or "unknown column" in err_text:
                msg = (
                    "Server database migration required. "
                    "Run: venv3/bin/python scripts/ensure_user_lifecycle_columns.py"
                )
                if wants_json:
                    return jsonify({"message": msg, "error": "db_migration_required"}), 503
                flash(msg, "danger")
                return redirect(url_for('auth.login'))
            if "un-acquired lock" in err_text or "gone away" in err_text:
                msg = "Database connection glitch — please try again in a few seconds."
                if wants_json:
                    return jsonify({"message": msg, "error": "db_connection"}), 503
                flash(msg, "warning")
                return redirect(url_for('auth.login'))
            if wants_json:
                return jsonify({"message": "Login failed. Please try again."}), 500
            flash("⚠️ An error occurred. Please try again.", "danger")
            return redirect(url_for('auth.login'))

    from flask_wtf.csrf import generate_csrf
    csrf_token = generate_csrf()
    try:
        platform_stats = get_platform_stats()
    except Exception:
        platform_stats = {
            'total_users': 0,
            'active_users': 0,
            'total_tracks': 0,
        }

    return render_template(
        'login.html',
        title=title,
        user=None,
        user_status=user_status,
        form=form,
        csrf_token=csrf_token,
        platform_stats=platform_stats,
    )


@auth_bp.route('/logout', methods=['GET', 'POST'])
def logout():
    return perform_logout()


@auth_bp.route('/resend_verification', methods=['GET', 'POST'])
def resend_verification():
    form = ResendVerificationForm()

    if form.validate_on_submit():
        email = (form.email.data or "").strip().lower()
        user = User.query.filter(func.lower(User.email) == email).first() if email else None

        if not user:
            flash('No account with that email.', 'danger')
            return redirect(url_for('auth.resend_verification'))

        if user.is_verified:
            flash('This account is already verified.', 'info')
            return redirect(url_for('auth.login'))

        if not send_verification_email(user, sync=True):
            flash(
                "Could not send verification email right now. "
                "Please try again later or contact support.",
                "danger",
            )
            return redirect(url_for("auth.resend_verification"))

        flash(
            "If your account is unverified, a confirmation email is on its way. "
            "Check your inbox and spam folder.",
            "success",
        )
        return redirect(url_for('auth.login'))

    return render_template('resend_verification.html', form=form)


@phone_auth_bp.route('/api/resend-verification', methods=['POST'])
@auth_bp.route('/api/resend-verification', methods=['POST'])
@csrf.exempt
def api_resend_verification():
    """Resend verification email for native mobile clients."""
    data = request.get_json(silent=True) or {}
    email = (data.get("email") or "").strip()
    if not email:
        return jsonify({"error": "Email is required.", "message": "Email is required."}), 400

    user = User.query.filter_by(email=email).first()
    if not user:
        return jsonify({
            "success": True,
            "message": "If an unverified account exists for that email, a new link was sent.",
        }), 200

    if user.is_verified:
        return jsonify({
            "success": True,
            "message": "If an unverified account exists for that email, a new link was sent.",
        }), 200

    last_sent = getattr(user, "verification_sent_at", None)
    if last_sent and (utc_now_naive() - last_sent).total_seconds() < 45:
        return jsonify({
            "error": "rate_limited",
            "message": "Please wait before requesting another verification email.",
        }), 429

    if not send_verification_email(user, sync=True):
        return jsonify({
            "error": "mail_failed",
            "message": "Could not send verification email right now. Try again later.",
        }), 503

    return jsonify({
        "success": True,
        "message": "Verification email sent. Check your inbox and spam folder.",
    }), 200

@auth_bp.route('/verify/<token>')
def verify_email(token):
    result = confirm_verification_token(token)

    if result == "expired":
        flash("Verification link has expired.", "danger")
        return redirect(url_for("auth.resend_verification"))
    elif result == "invalid":
        flash("Invalid verification link.", "danger")
        return redirect(url_for("auth.resend_verification"))

    email = result
    user = User.query.filter_by(email=email).first()
    if not user:
        flash("Invalid user.", "danger")
        return redirect(url_for("auth.resend_verification"))

    if user.is_verified:
        flash("Your account is already verified.", "info")
    else:
        user.is_verified = True
        user.email_verified = True
        safe_commit(db.session)
        try:
            from musicchain.core.trust_block_emitters import emit_email_verified

            emit_email_verified(int(user.id))
        except Exception:
            pass
        flash("Your account has been verified!", "success")

    return redirect(url_for("auth.login"))

@auth_bp.route('/forgot-password', methods=['GET', 'POST'])
def forgot_password():
    if request.method == 'POST':
        current_app.logger.info("forgot-password STEP 1: route entered")
        email = (request.form.get('email') or '').strip().lower()
        if not email:
            flash('Please enter your email address.', 'danger')
            return redirect(url_for('auth.forgot_password'))

        user = User.query.filter(func.lower(User.email) == email).first()
        current_app.logger.info(
            "forgot-password STEP 2: user lookup done (found=%s)",
            bool(user),
        )
        if user:
            try:
                current_app.logger.info("forgot-password STEP 3: generating reset token")
                token = get_reset_token(user.id)
                reset_url = url_for('auth.reset_password', token=token, _external=True)
                if not send_password_reset_email(user, reset_url, sync=False):
                    raise RuntimeError("mail queue returned failure")
                current_app.logger.info("forgot-password STEP 4: reset email queued")
            except Exception:
                current_app.logger.exception(
                    "forgot-password STEP 4: failed for %s", email
                )
                flash(
                    'Could not send reset email right now. Please try again later or contact support.',
                    'danger',
                )
                return redirect(url_for('auth.forgot_password'))

        flash(
            'If an account exists for that email, password reset instructions were sent. '
            'Check your inbox and spam folder.',
            'info',
        )
        return redirect(url_for('auth.login'))

    return render_template('forgot_password.html')

@auth_bp.route('/reset-password/<token>', methods=['GET', 'POST'])
def reset_password(token):
    user_id = verify_reset_token(token)
    if not user_id:
        flash('Invalid or expired token.', 'warning')
        return redirect(url_for('auth.forgot_password'))

    user = db.session.get(User, user_id)

    if request.method == 'POST':
        new_password = request.form.get('password')
        confirm_password = request.form.get('confirm_password')

        if new_password != confirm_password:
            flash('Passwords do not match.', 'danger')
            return redirect(request.url)

        user.set_password(new_password)  # ✅ hash is handled internally
        from musicchain.security.session_security import bump_user_session_version

        bump_user_session_version(user, db.session)
        safe_commit(db.session)
        flash('Password updated! You can now log in.', 'success')
        return redirect(url_for('auth.login'))

    return render_template('reset_password.html')

@auth_bp.route('/change-password', methods=['GET', 'POST'])
@login_required
def change_password():
    if request.method == 'POST':
        old_password = request.form.get('old_password')
        new_password = request.form.get('new_password')
        confirm_password = request.form.get('confirm_password')

        # ✅ Check current password
        if not current_user.check_password(old_password):
            flash('❌ Current password is incorrect.', 'danger')
            return redirect(request.url)

        # ✅ Confirm match
        if new_password != confirm_password:
            flash('⚠️ New passwords do not match.', 'warning')
            return redirect(request.url)

        # ✅ Update password
        current_user.set_password(new_password)  # your model method → hashes it
        safe_commit(db.session)

        # ✅ Force re-login for safety
        flash('✅ Password successfully changed. Please log in again.', 'success')
        return perform_logout()

    return render_template('change_password.html')

@auth_bp.route('/change-email', methods=['GET', 'POST'])
@login_required
def change_email():
    if request.method == 'POST':
        current_password = request.form.get('current_password')
        new_email = request.form.get('new_email')
        confirm_email = request.form.get('confirm_email')

        # ✅ Verify password
        if not current_user.check_password(current_password):
            flash('❌ Current password is incorrect.', 'danger')
            return redirect(request.url)

        # ✅ Confirm new emails match
        if new_email != confirm_email:
            flash('⚠️ New email addresses do not match.', 'warning')
            return redirect(request.url)

        # ✅ Check if email already exists
        existing_user = User.query.filter_by(email=new_email).first()
        if existing_user:
            flash('🚫 This email address is already in use.', 'danger')
            return redirect(request.url)

        # ✅ Update user email
        current_user.email = new_email
        safe_commit(db.session)

        # ✅ For safety: log user out and ask to log in again
        flash('✅ Email successfully changed. Please log in again using your new email address.', 'success')
        return perform_logout()

    return render_template('change_email.html')

@auth_bp.route('/api/check-auth')
def check_auth():
    """Check if user is authenticated (mobile session probe + lightweight profile)."""
    from routes.utils.mobile_api import json_with_session

    if not current_user.is_authenticated:
        return jsonify({
            'authenticated': False,
            'user_id': None,
        })

    return json_with_session({
        'authenticated': True,
        'user_id': current_user.id,
        'user': _login_user_payload(current_user),
    })

@auth_bp.route('/toggle-enhanced-login')
def toggle_enhanced_login():
    """Toggle enhanced login panel on/off"""
    current_setting = request.cookies.get('show_enhanced_login', 'true')
    new_setting = 'false' if current_setting == 'true' else 'true'
    
    response = make_response(redirect(request.referrer or url_for('auth.login')))
    response.set_cookie('show_enhanced_login', new_setting, max_age=31536000)
    return response

@auth_bp.route('/enhanced-login/<username>')
def enhanced_login(username):
    """Direct access to enhanced login panel for specific user"""
    from flask_wtf import FlaskForm
    fresh_form = FlaskForm()
    
    user = User.query.filter_by(username=username).first()
    if user:
        # This would need to be imported from wherever it's defined
        user_stats = {}  # get_user_login_stats(user.id)
        return render_template('login_panel.html', user=user, stats=user_stats, form=fresh_form)
    else:
        flash('User not found', 'error')
        return redirect(url_for('auth.login'))


@auth_bp.route('/reactivate', methods=['GET', 'POST'])
def reactivate_account():
    """Grace recovery for soft-disabled never-activated accounts."""
    from musicchain.users.economic_node import reactivate_soft_disabled_node

    wants_json = _wants_json_response(request) if request.method == 'POST' else False
    if request.method == 'GET':
        return render_template('reactivate_account.html', title='Reactivate Account')

    data = request.get_json(silent=True) or request.form.to_dict()
    email = (data.get('email') or '').strip()
    password = data.get('password') or ''
    user = User.query.filter_by(email=email).first()
    if not user or not user.check_password(password):
        if wants_json:
            return jsonify({"message": "Invalid email or password", "error": "invalid_credentials"}), 401
        flash("Invalid email or password.", "danger")
        return redirect(url_for('auth.reactivate_account'))

    node_state = (getattr(user, 'economic_node_state', None) or '').strip().lower()
    if node_state != 'soft_disabled':
        if wants_json:
            return jsonify({"message": "This account is not in a disabled state.", "error": "not_disabled"}), 400
        flash("This account does not require reactivation.", "info")
        return redirect(url_for('auth.login'))

    reactivate_soft_disabled_node(user)
    safe_commit(db.session)
    from musicchain.security.session_security import start_clean_authenticated_session

    start_clean_authenticated_session(user, session, remember=True)
    try:
        from musicchain.i18n.site_locale import mark_lang_login_toast

        mark_lang_login_toast(session)
    except Exception:
        pass

    try:
        claim_url = url_for('cash_claim.cash_claim')
    except Exception:
        claim_url = '/cash_claim'

    if wants_json:
        return jsonify({
            "success": True,
            "message": "Account reactivated. Claim your starter credits to activate your economic node.",
            "redirect": claim_url,
        })
    flash("Account reactivated. Claim your free credits to join the economic graph.", "success")
    return redirect(claim_url)


@phone_auth_bp.route('/api/account/economic-node')
@auth_bp.route('/api/account/economic-node')
@login_required
def economic_node_status():
    from musicchain.users.economic_node import user_node_summary

    return jsonify(user_node_summary(current_user))


@phone_auth_bp.route('/api/account/change-username', methods=['POST'])
@auth_bp.route('/api/account/change-username', methods=['POST'])
@login_required
@csrf.exempt
def api_change_username():
    """Allow authenticated users (including User_XXXX phone accounts) to rename themselves."""
    from musicchain.users.account_fusion import change_account_username

    data = request.get_json(silent=True) or request.form.to_dict() or {}
    new_username = data.get("username") or data.get("new_username") or ""
    res = change_account_username(db.session, current_user._get_current_object(), new_username)
    if not res.ok:
        return jsonify({"ok": False, "error": res.error}), res.status_code
    if not safe_commit(db.session):
        return jsonify({"ok": False, "error": "Failed to save username."}), 500
    return jsonify({"ok": True, "message": res.message, "username": current_user.username}), 200


@phone_auth_bp.route('/api/account/set-password', methods=['POST'])
@auth_bp.route('/api/account/set-password', methods=['POST'])
@login_required
@csrf.exempt
def api_set_account_password():
    """Set initial password for phone-registered accounts or update with current password."""
    from musicchain.security.session_security import bump_user_session_version

    data = request.get_json(silent=True) or request.form.to_dict() or {}
    new_password = data.get("new_password") or data.get("password") or ""
    current_password = data.get("current_password") or data.get("old_password") or ""
    if len(new_password) < 6:
        return jsonify({"ok": False, "error": "Password must be at least 6 characters."}), 400

    email_str = str(getattr(current_user, "email", "") or "").lower()
    is_phone_placeholder = email_str.endswith("@phone.musicchaini3.com") and bool(getattr(current_user, "phone_verified", False))
    if not is_phone_placeholder and not current_user.check_password(current_password):
        return jsonify({"ok": False, "error": "Current password is incorrect."}), 403

    current_user.set_password(new_password)
    bump_user_session_version(current_user._get_current_object(), db.session)
    if not safe_commit(db.session):
        return jsonify({"ok": False, "error": "Failed to update password."}), 500
    return jsonify({"ok": True, "message": "Password updated successfully."}), 200


@phone_auth_bp.route('/api/account/fuse-phone/send-code', methods=['POST'])
@auth_bp.route('/api/account/fuse-phone/send-code', methods=['POST'])
@login_required
@csrf.exempt
def api_fuse_phone_send_code():
    """Send an ownership-proof OTP code to link/fuse a phone number into the signed-in account."""
    from musicchain.users.account_fusion import issue_phone_fusion_challenge
    from routes.helpers.sms_delivery import send_phone_verification_code, sms_configured

    data = request.get_json(silent=True) or request.form.to_dict() or {}
    raw_phone = (data.get("phone") or data.get("phone_number") or "").strip()
    phone, code, err = issue_phone_fusion_challenge(session, user_id=current_user.id, phone_raw=raw_phone)
    if err or not phone or not code:
        return jsonify({"ok": False, "error": err or "Invalid phone number."}), 400

    delivery = send_phone_verification_code(current_user._get_current_object(), phone, code)
    channels = delivery.get("channels", [])
    if not channels:
        return jsonify({
            "ok": False,
            "error": "SMS/Telegram delivery is unavailable. Cannot send linking verification code.",
            "channels": [],
        }), 503
    return jsonify({
        "ok": True,
        "message": "Verification code sent for account linking.",
        "channels": channels,
    }), 200


@phone_auth_bp.route('/api/account/fuse-phone/confirm', methods=['POST'])
@auth_bp.route('/api/account/fuse-phone/confirm', methods=['POST'])
@login_required
@csrf.exempt
def api_fuse_phone_confirm():
    """Verify OTP ownership proof and fuse the phone number into the current account."""
    from musicchain.users.account_fusion import confirm_phone_fusion

    data = request.get_json(silent=True) or request.form.to_dict() or {}
    raw_phone = (data.get("phone") or data.get("phone_number") or "").strip()
    code = (data.get("code") or data.get("verification_code") or "").strip()

    res = confirm_phone_fusion(
        db.session,
        session,
        primary_user=current_user._get_current_object(),
        phone_raw=raw_phone,
        code=code,
    )
    if not res.ok:
        db.session.rollback()
        return jsonify({"ok": False, "error": res.error}), res.status_code
    if not safe_commit(db.session):
        db.session.rollback()
        return jsonify({"ok": False, "error": "Failed to link phone account."}), 500
    return jsonify({
        "ok": True,
        "message": res.message,
        "phone_number": current_user.phone_number,
        "merged_user_id": res.merged_user_id,
    }), 200


@phone_auth_bp.route('/api/account/security/status', methods=['GET'])
@auth_bp.route('/api/account/security/status', methods=['GET'])
@login_required
def api_account_security_status():
    from musicchain.security.twofa_service import get_twofa_status

    user = current_user._get_current_object()
    return jsonify({"ok": True, "security": get_twofa_status(user)}), 200


@phone_auth_bp.route('/api/account/2fa/totp/start', methods=['POST'])
@auth_bp.route('/api/account/2fa/totp/start', methods=['POST'])
@login_required
@csrf.exempt
def api_2fa_totp_start():
    from musicchain.security.twofa_service import start_totp_setup

    res = start_totp_setup(db.session, current_user._get_current_object())
    if not res.ok:
        db.session.rollback()
        return jsonify({"ok": False, "error": res.error}), res.status_code
    if not safe_commit(db.session):
        db.session.rollback()
        return jsonify({"ok": False, "error": "Could not initialize TOTP."}), 500
    return jsonify({"ok": True, "message": res.message, **(res.data or {})}), 200


@phone_auth_bp.route('/api/account/2fa/totp/confirm', methods=['POST'])
@auth_bp.route('/api/account/2fa/totp/confirm', methods=['POST'])
@login_required
@csrf.exempt
def api_2fa_totp_confirm():
    from musicchain.security.twofa_service import confirm_totp_setup

    data = request.get_json(silent=True) or {}
    otp = str(data.get("otp") or data.get("code") or "").strip()
    res = confirm_totp_setup(db.session, current_user._get_current_object(), otp)
    if not res.ok:
        db.session.rollback()
        return jsonify({"ok": False, "error": res.error}), res.status_code
    if not safe_commit(db.session):
        db.session.rollback()
        return jsonify({"ok": False, "error": "Could not enable TOTP."}), 500
    return jsonify({"ok": True, "message": res.message, **(res.data or {})}), 200


@phone_auth_bp.route('/api/account/2fa/totp/disable', methods=['POST'])
@auth_bp.route('/api/account/2fa/totp/disable', methods=['POST'])
@login_required
@csrf.exempt
def api_2fa_totp_disable():
    from musicchain.security.twofa_service import disable_totp

    data = request.get_json(silent=True) or {}
    res = disable_totp(
        db.session,
        current_user._get_current_object(),
        password=str(data.get("password") or ""),
        otp_code=str(data.get("otp") or data.get("code") or ""),
    )
    if not res.ok:
        db.session.rollback()
        return jsonify({"ok": False, "error": res.error}), res.status_code
    if not safe_commit(db.session):
        db.session.rollback()
        return jsonify({"ok": False, "error": "Could not disable TOTP."}), 500
    return jsonify({"ok": True, "message": res.message, **(res.data or {})}), 200


@phone_auth_bp.route('/api/account/2fa/email-otp/toggle', methods=['POST'])
@auth_bp.route('/api/account/2fa/email-otp/toggle', methods=['POST'])
@login_required
@csrf.exempt
def api_2fa_email_otp_toggle():
    from musicchain.security.twofa_service import set_email_otp_enabled

    data = request.get_json(silent=True) or {}
    res = set_email_otp_enabled(
        db.session,
        current_user._get_current_object(),
        enabled=bool(data.get("enabled")),
        password=str(data.get("password") or ""),
        otp_code=str(data.get("otp") or ""),
    )
    if not res.ok:
        db.session.rollback()
        return jsonify({"ok": False, "error": res.error}), res.status_code
    if not safe_commit(db.session):
        db.session.rollback()
        return jsonify({"ok": False, "error": "Could not update Email-OTP setting."}), 500
    return jsonify({"ok": True, "message": res.message, **(res.data or {})}), 200


@phone_auth_bp.route('/api/account/2fa/email-otp/send', methods=['POST'])
@auth_bp.route('/api/account/2fa/email-otp/send', methods=['POST'])
@csrf.exempt
def api_2fa_email_otp_send():
    from musicchain.security.twofa_service import issue_email_otp

    if current_user.is_authenticated:
        user = current_user._get_current_object()
    else:
        pending_uid = session.get("pending_email_otp_user_id")
        user = User.query.get(pending_uid) if pending_uid else None
        if not user:
            return jsonify({"ok": False, "error": "Authentication required."}), 401

    data = request.get_json(silent=True) or {}
    purpose = str(data.get("purpose") or "login").strip()[:32]
    code, res = issue_email_otp(db.session, user, purpose=purpose)
    if not res.ok or not code:
        db.session.rollback()
        return jsonify({"ok": False, "error": res.error}), res.status_code
    if not safe_commit(db.session):
        db.session.rollback()
        return jsonify({"ok": False, "error": "Could not store Email-OTP challenge."}), 500
    if not getattr(user, "email", None):
        return jsonify({"ok": False, "error": "No email address on file."}), 400
    msg = Message(subject="MusicChain Verification Code", recipients=[user.email])
    msg.body = f"Your MusicChain verification code is: {code} (valid for 10 minutes)."
    if not _dispatch_email(current_app._get_current_object(), msg, recipient=user.email, kind="2fa_email_otp", sync=True):
        return jsonify({"ok": False, "error": "Failed to send Email-OTP."}), 503
    return jsonify({"ok": True, "message": "Email verification code sent."}), 200


@phone_auth_bp.route('/api/account/2fa/email-otp/verify', methods=['POST'])
@auth_bp.route('/api/account/2fa/email-otp/verify', methods=['POST'])
@csrf.exempt
def api_2fa_email_otp_verify():
    from musicchain.security.twofa_service import verify_email_otp

    if current_user.is_authenticated:
        user = current_user._get_current_object()
    else:
        pending_uid = session.get("pending_email_otp_user_id")
        user = User.query.get(pending_uid) if pending_uid else None
        if not user:
            return jsonify({"ok": False, "error": "Authentication required."}), 401

    data = request.get_json(silent=True) or {}
    res = verify_email_otp(
        db.session,
        user,
        str(data.get("code") or ""),
        purpose=str(data.get("purpose") or "login").strip()[:32],
    )
    if not res.ok:
        safe_commit(db.session)
        return jsonify({"ok": False, "error": res.error}), res.status_code
    safe_commit(db.session)
    return jsonify({"ok": True, "message": res.message}), 200


@phone_auth_bp.route('/api/account/2fa/recovery-codes/regenerate', methods=['POST'])
@auth_bp.route('/api/account/2fa/recovery-codes/regenerate', methods=['POST'])
@login_required
@csrf.exempt
def api_2fa_recovery_regenerate():
    from musicchain.security.twofa_service import regenerate_recovery_codes

    data = request.get_json(silent=True) or {}
    res = regenerate_recovery_codes(
        db.session,
        current_user._get_current_object(),
        password=str(data.get("password") or ""),
        otp_code=str(data.get("otp") or ""),
    )
    if not res.ok:
        db.session.rollback()
        return jsonify({"ok": False, "error": res.error}), res.status_code
    if not safe_commit(db.session):
        db.session.rollback()
        return jsonify({"ok": False, "error": "Could not regenerate recovery codes."}), 500
    return jsonify({"ok": True, "message": res.message, **(res.data or {})}), 200


@phone_auth_bp.route('/api/account/fuse-accounts', methods=['POST'])
@auth_bp.route('/api/account/fuse-accounts', methods=['POST'])
@login_required
@csrf.exempt
def api_fuse_accounts():
    """Atomically fuse a re-authenticated secondary account into current_user."""
    from musicchain.security.twofa_service import verify_login_second_factor
    from musicchain.users.account_fusion import execute_verified_account_fusion

    primary = current_user._get_current_object()
    data = request.get_json(silent=True) or {}
    secondary_identity = (data.get("secondary_identity") or "").strip()
    secondary_password = str(data.get("secondary_password") or "")
    primary_password = str(data.get("primary_password") or "")
    confirm_target_id = int(data.get("confirm_target_user_id") or 0)

    secondary = _find_user_by_identity(secondary_identity) if secondary_identity else None
    if not secondary:
        return jsonify({"ok": False, "error": "Secondary account not found."}), 404

    primary_reauth = bool(primary_password and primary.check_password(primary_password))
    secondary_reauth = bool(secondary_password and secondary.check_password(secondary_password))

    if primary_reauth:
        p_2fa = verify_login_second_factor(
            db.session,
            primary,
            otp=str(data.get("primary_otp") or data.get("otp") or ""),
            email_otp=str(data.get("primary_email_otp") or ""),
            recovery_code=str(data.get("primary_recovery_code") or ""),
        )
        if not p_2fa.ok:
            safe_commit(db.session)
            return jsonify({"ok": False, "error": f"Primary 2FA: {p_2fa.error}"}), p_2fa.status_code

    if secondary_reauth:
        s_2fa = verify_login_second_factor(
            db.session,
            secondary,
            otp=str(data.get("secondary_otp") or ""),
            email_otp=str(data.get("secondary_email_otp") or ""),
            recovery_code=str(data.get("secondary_recovery_code") or ""),
        )
        if not s_2fa.ok:
            safe_commit(db.session)
            return jsonify({"ok": False, "error": f"Secondary 2FA: {s_2fa.error}"}), s_2fa.status_code

    res = execute_verified_account_fusion(
        db.session,
        primary_user_id=int(primary.id),
        secondary_user_id=int(secondary.id),
        confirm_target_user_id=confirm_target_id,
        primary_reauthenticated=primary_reauth,
        secondary_reauthenticated=secondary_reauth,
    )
    if not res.ok:
        db.session.rollback()
        return jsonify({"ok": False, "error": res.error}), res.status_code
    if not safe_commit(db.session):
        db.session.rollback()
        return jsonify({"ok": False, "error": "Account fusion failed."}), 500
    return jsonify({
        "ok": True,
        "message": res.message,
        "primary_user_id": int(primary.id),
        "merged_user_id": res.merged_user_id,
    }), 200


# Google OAuth routes (Gmail sign-in + nickname onboarding)
from routes.auth import google_oauth as _google_oauth  # noqa: F401,E402
