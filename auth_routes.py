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
import qrcode
import io
import base64
from datetime import datetime, timezone

from extensions import db, mail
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
    """Fully end the authenticated session (Flask-Login + remember cookie + DB token)."""
    user_id = current_user.id if getattr(current_user, "is_authenticated", False) else None

    logout_user()

    for key in ("user_id", "user_status", "_user_id", "_fresh", "_id"):
        session.pop(key, None)
    session.clear()
    session.modified = True

    if user_id:
        try:
            user = db.session.get(User, user_id)
            if user is not None and hasattr(user, "remember_token"):
                user.remember_token = None
                safe_commit(db.session)
        except Exception as exc:
            current_app.logger.warning("logout remember_token clear failed: %s", exc)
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
    s = URLSafeTimedSerializer(current_app.config['SECRET_KEY'])
    return s.dumps({'user_id': user_id})

def verify_reset_token(token, max_age=1800):
    s = URLSafeTimedSerializer(current_app.config['SECRET_KEY'])
    try:
        data = s.loads(token, max_age=max_age)
    except Exception:
        return None
    return data.get('user_id')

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


def flashmsg(message, category):
    """Flash message helper"""
    flash(message, category)


@auth_bp.route('/signup', methods=['GET', 'POST'])
def signup():
    title = "MusicChain - SignUp"
    user = current_user if current_user.is_authenticated else None
    user_status = session.get('user_status')
    referral_code = (request.args.get('ref') or request.form.get('referral_code') or "").strip()

    form = SignupForm()

    if user:
        return redirect(url_for('main.index'))

    if form.validate_on_submit():
        # Email uniqueness check with 13-day restriction for deleted accounts
        existing_email_user = User.query.filter_by(email=form.email.data).first()
        if existing_email_user:
            if existing_email_user.is_deleted:
                # Check if it's been less than 13 days since deletion
                if existing_email_user.deleted_at:
                    days_since_deletion = (utc_now_naive() - existing_email_user.deleted_at).days
                    if days_since_deletion < 13:
                        # Get original email from deletion info
                        original_email = existing_email_user.deletion_info.get('original_email', form.email.data) if existing_email_user.deletion_info else form.email.data
                        flashmsg(f"This email was recently deleted ({days_since_deletion} days ago). For security, you must wait {13 - days_since_deletion} more days before using this email again.", "danger")
                        return render_template('signup.html', title=title, user=user, user_status=user_status, form=form, referral_code=referral_code)
                    else:
                        # More than 13 days passed, allow reuse but warn about username
                        flashmsg("This email was previously deleted but can now be reused. You'll need to choose a different username.", "warning")
            else:
                # Active account with this email
                flashmsg("Email already exists. Please choose a different email.", "danger")
                return render_template('signup.html', title=title, user=user, user_status=user_status, form=form, referral_code=referral_code)

        # Username uniqueness check with restriction for deleted accounts
        existing_username_user = User.query.filter_by(username=form.username.data).first()
        if existing_username_user:
            if existing_username_user.is_deleted:
                # Username from deleted account cannot be reused - require different username
                original_username = existing_username_user.deletion_info.get('original_username', form.username.data) if existing_username_user.deletion_info else form.username.data
                flashmsg(f"This username belonged to a previously deleted account and cannot be reused. Please choose a different username.", "danger")
                return render_template('signup.html', title=title, user=user, user_status=user_status, form=form, referral_code=referral_code)
            else:
                # Active account with this username
                flashmsg("Username already exists. Please choose a different username.", "danger")
                return render_template('signup.html', title=title, user=user, user_status=user_status, form=form, referral_code=referral_code)

        # Create user and hash password using set_password
        meta = _normalize_role_meta(None)
        if referral_code:
            meta["referrer_code"] = referral_code
        new_user = User(
            username=form.username.data,
            email=form.email.data,
            profile_picture_path=None,
            is_verified=False,
            role_in_music_industry=meta
        )
        new_user.set_password(form.password.data)

        db.session.add(new_user)
        try:
            safe_commit(db.session)
            send_verification_email(new_user)
            flashmsg("✅ Signup successful! A verification email has been sent.", "success")
            return redirect(url_for('auth.login'))
        except Exception as e:
            db.session.rollback()
            current_app.logger.exception(
                "Error during signup for email '%s': %s",
                form.email.data,
                e,
            )
            error_message = "⚠️ An error occurred. Please try again."
            if current_app.config.get("ENV") == "development":
                error_message = f"⚠️ Signup failed: {e}"
            if request.is_json:
                return jsonify({"error": error_message}), 500
            flashmsg(error_message, "danger")

    # GET request or invalid form
    return render_template('signup.html', title=title, user=user, user_status=user_status, form=form, referral_code=referral_code)

def _login_user_payload(user):
    avatar_path = getattr(user, "profile_picture_path", None)
    return {
        "id": user.id,
        "username": user.username,
        "email": user.email,
        "profile_picture_path": avatar_path,
        "avatar": avatar_path,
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

            email = (data.get('email') or "").strip()
            password = data.get('password') or ""
            otp = (data.get('otp') or "").strip()

            user = _find_user_by_email(email)
            if not user or not user.check_password(password):
                if wants_json:
                    return jsonify({"message": "Invalid email or password"}), 401
                flash("⚠️ Invalid Email or Password", "danger")
                return redirect(url_for('auth.login'))

            if not user.is_verified:
                if wants_json:
                    return jsonify({
                        "message": "Verify your email before signing in. Check your inbox for the confirmation link.",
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

            # --- 2FA check (only if enabled) ---
            if getattr(user, "twofa_enabled", False) and user.twofa_secret:
                if not otp:
                    if wants_json:
                        return jsonify({"message": "2FA code required"}), 400
                    flash("⚠️ 2FA code required", "warning")
                    return redirect(url_for('auth.login'))

                if not verify_totp_code(user.twofa_secret, otp, window=1):
                    if wants_json:
                        return jsonify({"message": "Invalid 2FA code"}), 401
                    flash("⚠️ Invalid 2FA code", "warning")
                    return redirect(url_for('auth.login'))

            # --- success ---
            session.clear()
            login_user(user, remember=True)
            session['user_id'] = user.id
            session.permanent = True

            try:
                now = utc_now_naive()
                user.last_login = now
                user.last_seen = now
                if not safe_commit(db.session):
                    current_app.logger.warning(
                        "Login succeeded but last_login commit failed for %s",
                        email,
                    )
            except Exception as exc:
                current_app.logger.warning(
                    "Login succeeded but last_login update failed for %s: %s",
                    email,
                    exc,
                )
                try:
                    db.session.rollback()
                except Exception:
                    pass

            return _login_success_response(wants_json, dashboard_url, user=user)
        except Exception as exc:
            current_app.logger.exception("Login error for %s: %s", request.form.get('email'), exc)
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
        email = form.email.data
        user = User.query.filter_by(email=email).first()

        if not user:
            flash('No account with that email.', 'danger')
            return redirect(url_for('auth.resend_verification'))

        if user.is_verified:
            flash('This account is already verified.', 'info')
            return redirect(url_for('auth.login'))

        # Queue email — do not block the HTTP request on SMTP/Postfix.
        if not send_verification_email(user, sync=False):
            flash(
                "Could not queue verification email right now. "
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
        flash("Your account has been verified!", "success")

    return redirect(url_for("auth.login"))

@auth_bp.route('/forgot-password', methods=['GET', 'POST'])
def forgot_password():
    if request.method == 'POST':
        current_app.logger.info("forgot-password STEP 1: route entered")
        email = (request.form.get('email') or '').strip()
        if not email:
            flash('Please enter your email address.', 'danger')
            return redirect(url_for('auth.forgot_password'))

        user = User.query.filter_by(email=email).first()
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
    login_user(user, remember=True)
    session['user_id'] = user.id
    session.permanent = True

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


@auth_bp.route('/api/account/economic-node')
@login_required
def economic_node_status():
    from musicchain.users.economic_node import user_node_summary

    return jsonify(user_node_summary(current_user))


# Google OAuth routes (Gmail sign-in + nickname onboarding)
from routes.auth import google_oauth as _google_oauth  # noqa: F401,E402
