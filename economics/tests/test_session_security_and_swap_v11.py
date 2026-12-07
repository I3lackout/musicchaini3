"""Regression tests for revocable session versioning, signed tokens, and ID swap V1.1 security."""

from __future__ import annotations

import importlib.util
import sys
import types
from pathlib import Path

import pytest
from flask import Flask, jsonify, session
from flask_login import LoginManager, current_user, encode_cookie, login_required
from werkzeug.security import generate_password_hash

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


def _ensure_optional_module(name: str, **attrs):
    """Stub optional third-party modules only when absent in the test venv."""
    if name in sys.modules:
        return
    try:
        if importlib.util.find_spec(name) is not None:
            return
    except Exception:
        pass
    parts = name.split(".")
    for idx in range(1, len(parts)):
        parent = ".".join(parts[:idx])
        if parent not in sys.modules:
            sys.modules[parent] = types.ModuleType(parent)
        if idx > 1:
            grandparent = ".".join(parts[: idx - 1])
            setattr(sys.modules[grandparent], parts[idx - 1], sys.modules[parent])
    mod = types.ModuleType(name)
    for key, val in attrs.items():
        setattr(mod, key, val)
    sys.modules[name] = mod
    if len(parts) > 1:
        setattr(sys.modules[".".join(parts[:-1])], parts[-1], mod)


_ensure_optional_module("qrcode", make=lambda *args, **kwargs: None)
_ensure_optional_module("pyotp")
_ensure_optional_module("flask_socketio", SocketIO=object, emit=lambda *a, **kw: None, join_room=lambda *a, **kw: None, leave_room=lambda *a, **kw: None)
_ensure_optional_module("google_auth_oauthlib")
_ensure_optional_module("google_auth_oauthlib.flow", Flow=type("Flow", (), {}))
_ensure_optional_module("google")
_ensure_optional_module("google.oauth2")
_ensure_optional_module("google.oauth2.id_token")
_ensure_optional_module("google.auth")
_ensure_optional_module("google.auth.transport")
_ensure_optional_module("google.auth.transport.requests", Request=object)

import blockchain_models as bm  # noqa: E402
from extensions import db  # noqa: E402
from musicchain.security.session_security import (  # noqa: E402
    bump_user_session_version,
    install_session_security,
    issue_password_reset_token,
    resolve_verified_session_user_id,
    start_clean_authenticated_session,
    verify_password_reset_token,
)
from routes.auth.auth_routes import auth_bp  # noqa: E402
from routes.auth.google_oauth import _consume_handoff, _issue_handoff  # noqa: E402
from routes.live.live_session_socket import _resolve_user  # noqa: E402
from scripts.swap_user_ids_103_215 import swap_user_ids  # noqa: E402


def _make_security_app():
    app = Flask(
        __name__,
        template_folder=str(PROJECT_ROOT / "templates"),
        static_folder=str(PROJECT_ROOT / "static"),
    )
    app.config.update(
        SQLALCHEMY_DATABASE_URI="sqlite:///:memory:",
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
        SECRET_KEY="unit-test-session-security-secret",
        TESTING=True,
        WTF_CSRF_ENABLED=False,
        REMEMBER_COOKIE_NAME="remember_token",
    )
    db.init_app(app)
    login_manager = LoginManager(app)
    install_session_security(app, login_manager, db.session, bm.User)

    if auth_bp.name not in app.blueprints:
        app.register_blueprint(auth_bp)

    @app.route("/test/me")
    @login_required
    def _me():
        return jsonify(
            {
                "id": current_user.id,
                "username": current_user.username,
                "is_admin": bool(current_user.is_admin),
                "session_version": int(current_user.session_version or 0),
                "get_id": current_user.get_id(),
            }
        )

    @app.route("/test/admin")
    @login_required
    def _admin_only():
        if not bool(current_user.is_admin):
            return jsonify({"error": "forbidden"}), 403
        return jsonify({"ok": True, "admin_id": current_user.id})

    @app.route("/test/ix3-uid")
    def _ix3_uid():
        uid = resolve_verified_session_user_id(session, db.session, bm.User)
        return jsonify({"uid": uid})

    @app.route("/test/login/<int:uid>", methods=["POST"])
    def _test_login(uid: int):
        user = db.session.get(bm.User, uid)
        if user is None:
            return jsonify({"error": "not_found"}), 404
        start_clean_authenticated_session(user, session, remember=True)
        return jsonify({"ok": True, "id": user.id, "get_id": user.get_id()})

    tables = [
        bm.User.__table__,
        bm.UserI3Profile.__table__,
        bm.ActionBlock.__table__,
        bm.Track.__table__,
    ]

    with app.app_context():
        db.metadata.create_all(bind=db.engine, tables=tables)
        u103 = bm.User(
            id=103,
            username="!iThreei3!",
            email="ithree@example.test",
            password_hash=generate_password_hash("AdminPass103!"),
            is_admin=True,
            is_verified=True,
            session_version=0,
        )
        u215 = bm.User(
            id=215,
            username="I3oOoMeR",
            email="iboomer@example.test",
            password_hash=generate_password_hash("BoomerPass215!"),
            is_admin=False,
            is_verified=True,
            session_version=0,
        )
        db.session.add_all([u103, u215])
        db.session.commit()

    return app, tables


@pytest.fixture()
def sec_app():
    app, tables = _make_security_app()
    yield app
    with app.app_context():
        db.session.remove()
        db.metadata.drop_all(bind=db.engine, tables=tables)


def test_old_session_and_remember_cookies_rejected_after_swap_and_no_cross_account(sec_app):
    c103 = sec_app.test_client()
    c215 = sec_app.test_client()

    r103 = c103.post("/test/login/103")
    r215 = c215.post("/test/login/215")
    assert r103.status_code == 200 and r103.get_json()["get_id"] == "103:0"
    assert r215.status_code == 200 and r215.get_json()["get_id"] == "215:0"

    assert c103.get("/test/me").get_json()["username"] == "!iThreei3!"
    assert c215.get("/test/me").get_json()["username"] == "I3oOoMeR"
    assert c215.get("/test/admin").status_code == 403

    # Capture remember_token cookies prior to swap for standalone replay testing
    c103_remember = c103.get_cookie("remember_token")
    c215_remember = c215.get_cookie("remember_token")
    assert c103_remember is not None and c215_remember is not None

    # Execute atomic ID swap (bumps session_version 0 -> 1)
    with sec_app.app_context():
        res = swap_user_ids(db.session, execute=True, invalidate_tokens=True)
        assert res["status"] == "executed"
        assert db.session.get(bm.User, 103).session_version == 1
        assert db.session.get(bm.User, 215).session_version == 1

    # Replaying pre-swap session cookies must NOT authenticate either old or swapped account
    assert c103.get("/test/me").status_code == 401
    assert c103.get("/test/admin").status_code == 401
    assert c215.get("/test/me").status_code == 401
    assert c215.get("/test/admin").status_code == 401
    assert c103.get("/test/ix3-uid").get_json()["uid"] is None
    assert c215.get("/test/ix3-uid").get_json()["uid"] is None

    # Replaying pre-swap remember_token cookie alone on a fresh client must fail
    rem_client_103 = sec_app.test_client()
    rem_client_103.set_cookie("remember_token", c103_remember.value)
    assert rem_client_103.get("/test/me").status_code == 401
    assert rem_client_103.get("/test/admin").status_code == 401

    rem_client_215 = sec_app.test_client()
    rem_client_215.set_cookie("remember_token", c215_remember.value)
    assert rem_client_215.get("/test/me").status_code == 401

    # Fresh re-login authenticates the exact swapped identities and roles
    fresh_103 = sec_app.test_client()
    login_103 = fresh_103.post(
        "/login",
        json={"email": "iboomer@example.test", "password": "BoomerPass215!"},
    )
    assert login_103.status_code == 200
    me_103 = fresh_103.get("/test/me").get_json()
    assert me_103["id"] == 103
    assert me_103["username"] == "I3oOoMeR"
    assert me_103["is_admin"] is True
    assert me_103["get_id"] == "103:1"
    assert fresh_103.get("/test/admin").status_code == 200

    fresh_215 = sec_app.test_client()
    login_215 = fresh_215.post(
        "/login",
        json={"email": "ithree@example.test", "password": "AdminPass103!"},
    )
    assert login_215.status_code == 200
    me_215 = fresh_215.get("/test/me").get_json()
    assert me_215["id"] == 215
    assert me_215["username"] == "!iThreei3!"
    assert me_215["is_admin"] is False
    assert me_215["get_id"] == "215:1"
    assert fresh_215.get("/test/admin").status_code == 403


def test_legacy_unversioned_cookies_cannot_bypass_session_version(sec_app):
    client = sec_app.test_client()
    # Inject legacy session keys without :<version>
    with client.session_transaction() as sess:
        sess["_user_id"] = "103"
        sess["user_id"] = 103
        sess["_fresh"] = True

    assert client.get("/test/me").status_code == 401
    assert client.get("/test/admin").status_code == 401
    assert client.get("/test/ix3-uid").get_json()["uid"] is None

    # Inject legacy signed remember_token cookie containing unversioned "103"
    rem_client = sec_app.test_client()
    with sec_app.app_context():
        legacy_cookie = encode_cookie("103", key=sec_app.config["SECRET_KEY"])
    rem_client.set_cookie("remember_token", legacy_cookie)
    assert rem_client.get("/test/me").status_code == 401
    assert rem_client.get("/test/admin").status_code == 401


def test_session_fixation_keys_wiped_on_login(sec_app):
    client = sec_app.test_client()
    # Simulate attacker/stale fixation state before authentication
    with client.session_transaction() as sess:
        sess["user_id"] = 103
        sess["session_version"] = 0
        sess["acting_as"] = {"acting_as_user_id": 3}

    resp = client.post(
        "/login",
        json={"email": "iboomer@example.test", "password": "BoomerPass215!"},
    )
    assert resp.status_code == 200

    with client.session_transaction() as sess:
        assert sess.get("user_id") == 215
        assert sess.get("_user_id") == "215:0"
        assert "acting_as" not in sess

    me = client.get("/test/me").get_json()
    assert me["id"] == 215
    assert me["username"] == "I3oOoMeR"
    assert client.get("/test/admin").status_code == 403


def test_signed_reset_tokens_and_oauth_handoff_bound_to_session_version(sec_app):
    from itsdangerous import URLSafeTimedSerializer

    with sec_app.app_context():
        secret = sec_app.config["SECRET_KEY"]
        reset_tok = issue_password_reset_token(215, secret, db.session, bm.User)
        assert verify_password_reset_token(reset_tok, secret, db.session, bm.User) == 215

        # Legacy unsigned-version reset token is rejected
        legacy_tok = URLSafeTimedSerializer(secret).dumps({"user_id": 215})
        assert verify_password_reset_token(legacy_tok, secret, db.session, bm.User) is None

        handoff = _issue_handoff(215, session_version=0)

        # Swap bumps session_version -> both pre-swap reset token and handoff become invalid
        swap_user_ids(db.session, execute=True, invalidate_tokens=True)
        assert verify_password_reset_token(reset_tok, secret, db.session, bm.User) is None

        consumed = _consume_handoff(handoff)
        assert consumed == (215, 0)
        u215 = db.session.get(bm.User, 215)
        assert int(u215.session_version or 0) != consumed[1]


def test_websocket_helper_ignores_unauthenticated_user_id_spoof(sec_app):
    with sec_app.test_request_context("/"):
        uid, uname = _resolve_user({"user_id": 103})
        assert uid is None and uname == "Anonymous"

    with sec_app.test_request_context("/"):
        u215 = db.session.get(bm.User, 215)
        bump_user_session_version(u215, db.session)
        db.session.commit()
        session["user_id"] = 215
        session["session_version"] = 0
        assert resolve_verified_session_user_id(session, db.session, bm.User) is None
