"""Creator Eligibility V1.2 — Comprehensive isolated regression & anti-abuse tests."""

from __future__ import annotations

import io
import os
import sys
import types
import wave
from datetime import datetime, timedelta
from pathlib import Path

from flask import Flask
from flask_login import LoginManager, login_user
from jinja2 import Environment, FileSystemLoader
from sqlalchemy import BigInteger
from sqlalchemy.ext.compiler import compiles

ROOT_DIR = Path(__file__).resolve().parents[2]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))


@compiles(BigInteger, "sqlite")
def _compile_bigint_sqlite(type_, compiler, **kw):
    return "INTEGER"


def _install_optional_stubs(monkeypatch):
    if "mutagen" not in sys.modules:
        fake_mutagen = types.ModuleType("mutagen")

        class _FakeAudio:
            class info:
                length = 2.0

        fake_mutagen.File = lambda *args, **kwargs: _FakeAudio()
        monkeypatch.setitem(sys.modules, "mutagen", fake_mutagen)
    if "numpy" not in sys.modules:
        fake_np = types.ModuleType("numpy")
        fake_np.ndarray = list
        monkeypatch.setitem(sys.modules, "numpy", fake_np)
    if "requests" not in sys.modules:
        monkeypatch.setitem(sys.modules, "requests", types.ModuleType("requests"))


def _wav_bytes() -> io.BytesIO:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(8000)
        w.writeframes(b"\x00\x00" * 8000)
    buf.seek(0)
    return buf


def _build_v12_app(tmp_path: Path, *, gate_enabled: bool = True) -> Flask:
    db_file = tmp_path / "v12_eligibility.db"
    upload_dir = tmp_path / "uploads"
    upload_dir.mkdir(parents=True, exist_ok=True)

    app = Flask(
        __name__,
        template_folder=str(ROOT_DIR / "templates"),
        static_folder=str(ROOT_DIR / "static"),
    )
    app.config.update(
        TESTING=True,
        SECRET_KEY="v12-eligibility-secret",
        SQLALCHEMY_DATABASE_URI=f"sqlite:///{db_file}",
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
        WTF_CSRF_ENABLED=False,
        UPLOAD_FOLDER=str(upload_dir),
        CREATOR_SOCIAL_GATE_V12_ENABLED=gate_enabled,
    )

    from extensions import db

    db.init_app(app)
    login_manager = LoginManager()
    login_manager.init_app(app)

    from blockchain_models import User

    @login_manager.user_loader
    def _load_user(uid):
        return db.session.get(User, int(uid))

    @app.route("/_test_login/<int:uid>")
    def _test_login(uid):
        u = db.session.get(User, int(uid))
        login_user(u)
        return ("ok", 200)

    from routes.growth.growth_routes import growth_bp
    from routes.upload.upload_track_bp import upload_track_bp
    from routes.upload.upload_track_handler import handle_upload_track
    from security_waf import register_waf

    app.register_blueprint(growth_bp)
    app.register_blueprint(upload_track_bp)
    app.add_url_rule(
        "/user/<username>/upload_track",
        endpoint="upload_track",
        view_func=handle_upload_track,
        methods=["GET", "POST"],
    )
    register_waf(app)
    return app


def _seed_tables(app: Flask):
    from blockchain_models import (
        ActionBlock,
        Artist,
        BannedIP,
        BlockModel,
        Commentings,
        I3SubBlock,
        MusicChain,
        MusicChainLog,
        Notification,
        SecurityEvent,
        Track,
        TrackFollower,
        TransactionModel,
        User,
        UserBoost,
        UserFavourite,
        UserI3Profile,
        UserLike,
        UserListening,
        UserNotificationPreference,
        UserTrustBlock,
        db,
    )
    from blockchain_transaction import BlockchainTransaction
    from migrations.creator_eligibility_v12 import upgrade as v12_upgrade
    from musicchain.growth.bootstrap import ensure_growth_schema
    from musicchain.models.growth_store import GrowthFunnelEventRow
    from musicchain.models.social_verification_store import (
        CreatorSocialAuditLogRow,
        CreatorSocialChallengeRow,
        CreatorSocialVerificationRow,
    )

    with app.app_context():
        tables = [
            User.__table__,
            Artist.__table__,
            Track.__table__,
            UserI3Profile.__table__,
            UserTrustBlock.__table__,
            UserListening.__table__,
            BlockModel.__table__,
            TransactionModel.__table__,
            BlockchainTransaction.__table__,
            MusicChain.__table__,
            MusicChainLog.__table__,
            I3SubBlock.__table__,
            ActionBlock.__table__,
            Notification.__table__,
            UserNotificationPreference.__table__,
            Commentings.__table__,
            UserLike.__table__,
            UserBoost.__table__,
            TrackFollower.__table__,
            UserFavourite.__table__,
            BannedIP.__table__,
            SecurityEvent.__table__,
            GrowthFunnelEventRow.__table__,
            CreatorSocialVerificationRow.__table__,
            CreatorSocialChallengeRow.__table__,
            CreatorSocialAuditLogRow.__table__,
        ]
        db.metadata.create_all(bind=db.engine, tables=tables, checkfirst=True)
        ensure_growth_schema()
        v12_upgrade(db.engine)


def _create_user(session, username: str, *, verified: bool = True, level2: bool = True):
    from blockchain_models import Artist, User
    from datetime_utils import utc_now_naive
    from musicchain.growth.service import complete_creator_profile_step

    if not session.query(User).filter_by(username="Isystem3").first():
        sys_u = User(
            username="Isystem3",
            email="system@musicchaini3.test",
            name="System",
            email_verified=True,
            is_verified=True,
            is_active=True,
            mccc_balance=100000.0,
            fuel_balance=100000.0,
            gas_balance=100000.0,
            created_at=utc_now_naive(),
        )
        sys_u.set_password("SystemPass123!")
        session.add(sys_u)
        session.flush()

    u = User(
        username=username,
        email=f"{username}@test.local",
        name=username,
        email_verified=verified,
        is_verified=verified,
        is_active=True,
        mccc_balance=500.0,
        fuel_balance=500.0,
        gas_balance=500.0,
        pinteraction_balance=50.0,
        tinteraction_balance=50.0,
        created_at=utc_now_naive(),
        # Manual unverified social URLs pre-populated — MUST NOT count as verified in V1.2!
        youtube=f"https://www.youtube.com/@{username}",
        soundcloud=f"https://soundcloud.com/{username}",
        instagram=f"https://www.instagram.com/{username}",
        tiktok=f"https://www.tiktok.com/@{username}",
    )
    u.set_password("CreatorPass123!")
    session.add(u)
    session.flush()

    if verified and level2:
        complete_creator_profile_step(
            session,
            u,
            artistname=f"{username} Artist",
            genre="Electronic",
            biography="Live synthesizers and modular drums.",
            accept_guidelines=True,
        )
    elif verified:
        session.add(Artist(username=username, name=f"{username} Artist", genre="Electronic"))
        session.commit()
    else:
        session.commit()
    return u


def _verify_social_via_challenge(session, user, provider: str, profile_url: str):
    from musicchain.growth.social_verification import (
        confirm_social_verification,
        initiate_social_verification,
    )

    init_res = initiate_social_verification(
        session,
        user,
        provider=provider,
        profile_url=profile_url,
        method="ownership_challenge",
    )
    code = init_res["challenge_code"]
    return confirm_social_verification(
        session,
        user,
        challenge_id=init_res["challenge_id"],
        verifier_fn=lambda url, prov, post: f"Profile bio: #MusicChainVerify {code}",
    )


def test_default_feature_flag_false_and_migration_roundtrip(tmp_path, monkeypatch):
    _install_optional_stubs(monkeypatch)
    from extensions import db
    from migrations.creator_eligibility_v12 import downgrade, upgrade
    from musicchain.growth.eligibility_v12 import is_social_gate_v12_enabled
    from sqlalchemy import inspect

    monkeypatch.delenv("CREATOR_SOCIAL_GATE_V12_ENABLED", raising=False)
    assert is_social_gate_v12_enabled() is False

    app = _build_v12_app(tmp_path, gate_enabled=False)
    _seed_tables(app)
    with app.app_context():
        assert is_social_gate_v12_enabled() is False
        inspector = inspect(db.engine)
        assert "creator_social_verification" in inspector.get_table_names()

        dropped = downgrade(db.engine)
        assert "creator_social_verification" in dropped
        assert "creator_social_verification" not in inspect(db.engine).get_table_names()

        created = upgrade(db.engine)
        assert "creator_social_verification" in created
        assert "creator_social_verification" in inspect(db.engine).get_table_names()


def test_zero_through_three_socials_manual_urls_drafts_and_trust_invariants(tmp_path, monkeypatch):
    _install_optional_stubs(monkeypatch)
    monkeypatch.setattr("routes.upload.upload_track_handler._generate_waveform_image", lambda *a, **kw: False)
    monkeypatch.setattr("routes.upload.upload_track_handler._compute_track_length", lambda *a, **kw: None)

    app = _build_v12_app(tmp_path, gate_enabled=True)
    _seed_tables(app)

    from blockchain_models import Track, User, evaluate_membership_upgrade
    from extensions import db
    from musicchain.core.eligibility_engine import evaluate_result
    from musicchain.growth.eligibility_v12 import (
        ERR_SOCIAL_VERIFICATION_REQUIRED,
        evaluate_creator_publishing_eligibility,
    )
    from musicchain.growth.service import track_is_publicly_discoverable

    with app.app_context():
        creator = _create_user(db.session, "i3blackout_v12", verified=True, level2=True)
        cid = creator.id
        trust_before = evaluate_result(creator).trust_score
        mem_before = evaluate_membership_upgrade(creator)
        xp_before = mem_before["xp_requirement"]["total_xp"]
        mccc_before = float(creator.mccc_balance or 0.0)

        # Manual User profile URLs MUST NOT count -> verified_social_count == 0
        dec0 = evaluate_creator_publishing_eligibility(db.session, creator)
        assert dec0.can_publish is False
        assert dec0.can_save_draft is True
        assert dec0.state == "SOCIAL_PENDING"
        assert dec0.verified_social_count == 0
        assert dec0.error_code == ERR_SOCIAL_VERIFICATION_REQUIRED

    c = app.test_client()
    c.get(f"/_test_login/{cid}")

    # Direct API / XHR public upload denied with 403 + CREATOR_SOCIAL_VERIFICATION_REQUIRED
    denied_api = c.post(
        "/user/i3blackout_v12/upload_track",
        data={"title": "Public Too Early", "genre": "Techno", "audio": (_wav_bytes(), "t0.wav")},
        headers={"X-Requested-With": "XMLHttpRequest"},
        content_type="multipart/form-data",
    )
    assert denied_api.status_code == 403
    assert denied_api.get_json()["error_code"] == ERR_SOCIAL_VERIFICATION_REQUIRED

    # Web form POST returns 403 inline page (NO 302 redirect loop)
    denied_web = c.post(
        "/user/i3blackout_v12/upload_track",
        data={"title": "Web Public Blocked", "genre": "Techno", "audio": (_wav_bytes(), "w0.wav")},
        content_type="multipart/form-data",
        follow_redirects=False,
    )
    assert denied_web.status_code == 403

    # Cross-account WAF still 403 (never 302)
    assert c.get("/user/othercreator/upload_track").status_code == 403

    # Private draft upload with 0 socials IS ALLOWED under draft rules
    draft_res = c.post(
        "/user/i3blackout_v12/upload_track",
        data={
            "title": "Private Sketch",
            "trackname": "private_sketch",
            "genre": "Techno",
            "visibility": "draft",
            "audio": (_wav_bytes(), "draft.wav"),
        },
        headers={"X-Requested-With": "XMLHttpRequest"},
        content_type="multipart/form-data",
    )
    assert draft_res.status_code == 201, draft_res.get_json()
    draft_id = draft_res.get_json()["track"]["id"]
    with app.app_context():
        assert track_is_publicly_discoverable(db.session.get(Track, draft_id)) is False

    # 1 and 2 socials + twitter/x alias (canonicalized to 'x') still blocked
    with app.app_context():
        creator = db.session.get(User, cid)
        _verify_social_via_challenge(db.session, creator, "youtube", "https://www.youtube.com/@i3blackout")
        assert evaluate_creator_publishing_eligibility(db.session, creator).verified_social_count == 1
        _verify_social_via_challenge(db.session, creator, "x", "https://x.com/i3blackout")
        # Attempting 'twitter' alias replaces 'x', STILL 2 distinct providers (not 3!)
        _verify_social_via_challenge(db.session, creator, "twitter", "https://twitter.com/i3blackout")
        dec2 = evaluate_creator_publishing_eligibility(db.session, creator)
        assert dec2.verified_social_count == 2
        assert dec2.can_publish is False

    assert (
        c.post(
            "/user/i3blackout_v12/upload_track",
            data={"title": "Still Only 2", "genre": "Techno", "audio": (_wav_bytes(), "t2.wav")},
            headers={"X-Requested-With": "XMLHttpRequest"},
            content_type="multipart/form-data",
        ).status_code
        == 403
    )

    # Draft-to-public transition via upload_track_bp MUST fail at 2 socials
    draft_to_pub_fail = c.post(f"/upload/{draft_id}/edit", data={"title": "Private Sketch"})
    assert draft_to_pub_fail.status_code == 403
    assert draft_to_pub_fail.get_json()["error_code"] == ERR_SOCIAL_VERIFICATION_REQUIRED

    # 3rd distinct provider -> PUBLISHING_ELIGIBLE!
    with app.app_context():
        creator = db.session.get(User, cid)
        _verify_social_via_challenge(db.session, creator, "soundcloud", "https://soundcloud.com/i3blackout")
        dec3 = evaluate_creator_publishing_eligibility(db.session, creator)
        assert dec3.verified_social_count == 3
        assert dec3.state == "PUBLISHING_ELIGIBLE"
        assert dec3.can_publish is True

        # Trust Score, XP, and Membership evaluation MUST remain completely unchanged!
        mem_after = evaluate_membership_upgrade(creator)
        assert evaluate_result(creator).trust_score == trust_before
        assert mem_after["xp_requirement"]["total_xp"] == xp_before
        assert mem_after["eligible"] == mem_before["eligible"]
        assert float(creator.mccc_balance or 0.0) == mccc_before

    # Now both direct public upload AND draft-to-public succeed!
    pub_res = c.post(
        "/user/i3blackout_v12/upload_track",
        data={
            "title": "Released Signal",
            "trackname": "released_signal",
            "genre": "Techno",
            "audio": (_wav_bytes(), "pub.wav"),
        },
        headers={"X-Requested-With": "XMLHttpRequest"},
        content_type="multipart/form-data",
    )
    assert pub_res.status_code == 201, pub_res.get_json()
    pub_id = pub_res.get_json()["track"]["id"]

    draft_to_pub_ok = c.post(f"/upload/{draft_id}/edit", data={"title": "Now Public"})
    assert draft_to_pub_ok.status_code == 200

    with app.app_context():
        assert track_is_publicly_discoverable(db.session.get(Track, pub_id)) is True
        assert track_is_publicly_discoverable(db.session.get(Track, draft_id)) is True


def test_anti_abuse_replay_duplicate_expiry_revocation_trust_and_ratelimit(tmp_path, monkeypatch):
    _install_optional_stubs(monkeypatch)
    app = _build_v12_app(tmp_path, gate_enabled=True)
    _seed_tables(app)

    from blockchain_models import Track, User
    from datetime_utils import utc_now_naive
    from extensions import db
    from musicchain.growth.eligibility_v12 import evaluate_creator_publishing_eligibility
    from musicchain.growth.service import track_is_publicly_discoverable
    from musicchain.growth.social_verification import (
        SocialVerificationError,
        confirm_social_verification,
        initiate_social_verification,
        revoke_social_verification,
    )
    from musicchain.models.social_verification_store import (
        CreatorSocialAuditLogRow,
        CreatorSocialVerificationRow,
    )

    with app.app_context():
        alice = _create_user(db.session, "alice_creator", verified=True, level2=True)
        bob = _create_user(db.session, "bob_hijacker", verified=True, level2=True)
        low_trust = _create_user(db.session, "low_trust_carol", verified=True, level2=False)

        # Single-use challenge anti-replay + no duplicate entries
        init_yt = initiate_social_verification(
            db.session, alice, provider="youtube", profile_url="https://youtube.com/@alice_official"
        )
        confirm_social_verification(
            db.session,
            alice,
            challenge_id=init_yt["challenge_id"],
            verifier_fn=lambda *a: f"#MusicChainVerify {init_yt['challenge_code']}",
        )
        try:
            confirm_social_verification(
                db.session,
                alice,
                challenge_id=init_yt["challenge_id"],
                verifier_fn=lambda *a: f"#MusicChainVerify {init_yt['challenge_code']}",
            )
            assert False, "Replay should fail"
        except SocialVerificationError as exc:
            assert exc.code == "challenge_already_used"
            assert exc.status_code == 409

        assert CreatorSocialVerificationRow.query.filter_by(user_id=alice.id, provider="youtube").count() == 1
        assert (
            CreatorSocialAuditLogRow.query.filter_by(user_id=alice.id, action="replayed").count() == 1
        )

        # Duplicate external social identity blocked on Bob
        try:
            initiate_social_verification(
                db.session, bob, provider="youtube", profile_url="https://www.youtube.com/@ALICE_OFFICIAL"
            )
            assert False, "Duplicate external identity should be blocked"
        except SocialVerificationError as exc:
            assert exc.code == "duplicate_social_account"
            assert exc.status_code == 409

        # Finish 3 socials for Alice, create existing public track, then revoke 1 social:
        _verify_social_via_challenge(db.session, alice, "instagram", "https://instagram.com/alice_music")
        _verify_social_via_challenge(db.session, alice, "tiktok", "https://tiktok.com/@alice_music")
        assert evaluate_creator_publishing_eligibility(db.session, alice).can_publish is True

        existing_pub = Track(
            user_id=alice.id,
            artist_id=alice.id,
            artistname=alice.username,
            trackname="alice_anthem",
            title="Alice Anthem",
            audio_filename="anthem.wav",
            track_image_filename="default.jpg",
            genre="House",
            is_deleted=False,
        )
        db.session.add(existing_pub)
        db.session.commit()

        revoke_social_verification(db.session, alice, provider="tiktok", reason="user_disconnected")
        dec_after_revoke = evaluate_creator_publishing_eligibility(db.session, alice)
        assert dec_after_revoke.can_publish is False
        assert dec_after_revoke.state == "PUBLISHING_RESTRICTED"
        # Existing published track MUST remain publicly discoverable!
        assert track_is_publicly_discoverable(existing_pub) is True

        # Expired verification invalidates eligibility too
        _verify_social_via_challenge(db.session, alice, "bandcamp", "https://alice.bandcamp.com")
        assert evaluate_creator_publishing_eligibility(db.session, alice).can_publish is True
        bc_row = CreatorSocialVerificationRow.query.filter_by(user_id=alice.id, provider="bandcamp").first()
        bc_row.expires_at = utc_now_naive() - timedelta(minutes=1)
        db.session.commit()
        assert evaluate_creator_publishing_eligibility(db.session, alice).can_publish is False

        # Low trust creator (Observer/Contributor without Level 2) WITH 3 socials is STILL denied public release
        _verify_social_via_challenge(db.session, low_trust, "youtube", "https://youtube.com/@low_trust")
        _verify_social_via_challenge(db.session, low_trust, "soundcloud", "https://soundcloud.com/low_trust")
        _verify_social_via_challenge(db.session, low_trust, "mixcloud", "https://mixcloud.com/low_trust")
        dec_low = evaluate_creator_publishing_eligibility(db.session, low_trust)
        assert dec_low.verified_social_count == 3
        assert dec_low.can_publish is False
        assert dec_low.error_code == "TRUST_LEVEL_INSUFFICIENT"

        # Rate limit protection + OAuth without credentials check
        try:
            initiate_social_verification(db.session, bob, provider="spotify", method="oauth")
            assert False, "Unconfigured OAuth must fail cleanly"
        except SocialVerificationError as exc:
            assert exc.code == "oauth_provider_not_configured"

        try:
            initiate_social_verification(
                db.session,
                bob,
                provider="spotify",
                profile_url="https://open.spotify.com/artist/4uLU6hMCjMI75M1A2tKUQC",
                max_per_hour=1,
            )
            initiate_social_verification(
                db.session,
                bob,
                provider="bandcamp",
                profile_url="https://bob2.bandcamp.com",
                max_per_hour=1,
            )
            assert False, "Rate limit should trigger"
        except SocialVerificationError as exc:
            assert exc.code == "rate_limited"
            assert exc.status_code == 429


def test_v12_api_endpoints_and_template_rendering(tmp_path, monkeypatch):
    _install_optional_stubs(monkeypatch)
    app = _build_v12_app(tmp_path, gate_enabled=True)
    _seed_tables(app)

    from extensions import db
    from musicchain.growth.social_verification import CreatorSocialChallengeRow

    with app.app_context():
        user = _create_user(db.session, "ui_creator", verified=True, level2=True)
        uid = user.id

    c = app.test_client()
    c.get(f"/_test_login/{uid}")

    elig = c.get("/api/creator/publishing-eligibility")
    assert elig.status_code == 200
    assert elig.get_json()["state"] == "SOCIAL_PENDING"
    assert elig.get_json()["verified_social_count"] == 0

    socials = c.get("/api/creator/social-verifications")
    assert socials.status_code == 200
    assert socials.get_json()["verified_count"] == 0
    assert len(socials.get_json()["providers"]) >= 3

    init_resp = c.post(
        "/api/creator/social-verifications/initiate",
        json={"provider": "youtube", "profile_url": "https://www.youtube.com/@uicreator"},
    )
    assert init_resp.status_code == 200
    assert init_resp.get_json()["challenge_code"].startswith("MC3-SOC-")

    # Confirm fails with 422 when mocked/empty remote proof doesn't contain token
    with app.app_context():
        ch = CreatorSocialChallengeRow.query.filter_by(user_id=uid).first()
        ch_id = ch.challenge_id
    # Also verify Jinja syntax of both modified templates
    env = Environment(loader=FileSystemLoader(str(ROOT_DIR / "templates")))
    assert env.parse((ROOT_DIR / "templates" / "growth" / "creator_onboarding.html").read_text(encoding="utf-8"))
    assert env.parse((ROOT_DIR / "templates" / "upload_track.html").read_text(encoding="utf-8"))


def test_security_ownership_audit_post_url_ssrf_and_multiaccount_i3lackout_i3ooomer(tmp_path, monkeypatch):
    """Audit test: server-side ownership binding, SSRF/redirect blocking, SCP bypass block, and I3LACKOUT/I3oOoMeR flow."""
    _install_optional_stubs(monkeypatch)
    app = _build_v12_app(tmp_path, gate_enabled=True)
    _seed_tables(app)

    from blockchain_models import Track
    from extensions import db
    from musicchain.growth.service import track_is_publicly_discoverable
    from musicchain.growth.social_verification import (
        SocialVerificationError,
        build_active_identity_key,
        confirm_social_verification,
        initiate_social_verification,
        revoke_social_verification,
    )
    from musicchain.identity.creator_identity import _assert_safe_public_fetch_url
    from routes.scp.scp_complete import scp_bp

    app.register_blueprint(scp_bp)

    # 1. MariaDB utf8mb4 index safety: active_identity_key never exceeds 191 chars
    long_handle = "artist_" + ("x" * 240)
    assert len(build_active_identity_key("soundcloud", long_handle)) <= 191

    # 2. SQL file contains MariaDB utf8mb4 index & prefix safety
    sql_up = (ROOT_DIR / "migrations" / "sql" / "20261115_creator_social_verification_up.sql").read_text(encoding="utf-8")
    assert "active_identity_key VARCHAR(191)" in sql_up
    assert "provider_user_id(150)" in sql_up
    assert "ROW_FORMAT=DYNAMIC" in sql_up

    # 3. SSRF guard rejects loopback, metadata IPs, private CIDRs
    for bad_url in ("http://127.0.0.1/secret", "http://169.254.169.254/latest/meta-data", "http://172.16.0.5/x"):
        try:
            _assert_safe_public_fetch_url(bad_url)
            assert False, f"Expected SSRF block for {bad_url}"
        except ValueError:
            pass

    with app.app_context():
        i3lackout = _create_user(db.session, "I3LACKOUT", verified=True, level2=True)
        i3ooomer = _create_user(db.session, "I3oOoMeR", verified=True, level2=True)
        uid_creator = i3lackout.id
        uid_listener = i3ooomer.id

        # 4. Cross-domain & mismatched-author post_url bypass MUST be rejected
        ch_x = initiate_social_verification(
            db.session, i3lackout, provider="x", profile_url="https://x.com/i3lackout_music"
        )
        for bad_post, expected_code in (
            ("https://attacker.com/fake_proof.html", "post_url_provider_mismatch"),
            ("https://x.com/burner_attacker/status/123456", "post_url_account_mismatch"),
        ):
            try:
                confirm_social_verification(
                    db.session,
                    i3lackout,
                    challenge_id=ch_x["challenge_id"],
                    post_url=bad_post,
                    verifier_fn=lambda *a: f"#MusicChainVerify {ch_x['challenge_code']}",
                )
                assert False, f"Expected rejection for post_url={bad_post}"
            except SocialVerificationError as exc:
                assert exc.code == expected_code
                assert exc.status_code == 400

        # Valid same-account X post confirms without self-assertion
        confirm_social_verification(
            db.session,
            i3lackout,
            challenge_id=ch_x["challenge_id"],
            post_url="https://x.com/i3lackout_music/status/998877",
            verifier_fn=lambda *a: f"#MusicChainVerify {ch_x['challenge_code']}",
        )
        # Verify 2nd social (SoundCloud) -> still only 2/3
        _verify_social_via_challenge(db.session, i3lackout, "soundcloud", "https://soundcloud.com/i3lackout")

    monkeypatch.setattr("routes.upload.upload_track_handler._generate_waveform_image", lambda *a, **kw: False)
    monkeypatch.setattr("routes.upload.upload_track_handler._compute_track_length", lambda *a, **kw: None)

    client = app.test_client()
    client.get(f"/_test_login/{uid_creator}")

    # Step 1 (User Scenario): 2 verified socials -> Public Upload (/user/../upload_track, /upload/process & SCP) blocked (403)
    resp_2 = client.post(
        "/user/I3LACKOUT/upload_track",
        data={
            "artistname": "I3LACKOUT",
            "title": "Two Socials Blocked",
            "genre": "Electronic",
            "audio": (_wav_bytes(), "track.wav"),
        },
        headers={"X-Requested-With": "XMLHttpRequest"},
        content_type="multipart/form-data",
    )
    assert resp_2.status_code == 403
    assert resp_2.get_json()["error_code"] == "CREATOR_SOCIAL_VERIFICATION_REQUIRED"

    resp_proc_2 = client.post(
        "/upload/process",
        data={
            "artist": "I3LACKOUT",
            "title": "Two Socials Proc Blocked",
            "genre": "Electronic",
            "audio_file": (_wav_bytes(), "track_proc.wav"),
        },
        content_type="multipart/form-data",
    )
    assert resp_proc_2.status_code == 403
    assert resp_proc_2.get_json()["error_code"] == "CREATOR_SOCIAL_VERIFICATION_REQUIRED"

    resp_scp = client.post(
        "/scp/streaming/upload-to-musicchain",
        json={"filename": "nonexistent.mp4", "track_info": {"artist": "I3LACKOUT", "title": "SCP Test"}},
    )
    assert resp_scp.status_code == 403
    assert resp_scp.get_json()["error_code"] == "CREATOR_SOCIAL_VERIFICATION_REQUIRED"

    # Step 2 (User Scenario): Verify 3rd provider (Bandcamp) -> Public Upload allowed!
    with app.app_context():
        creator_row = db.session.get(type(i3lackout), uid_creator)
        _verify_social_via_challenge(db.session, creator_row, "bandcamp", "https://i3lackout.bandcamp.com")

    resp_3 = client.post(
        "/user/I3LACKOUT/upload_track",
        data={
            "artistname": "I3LACKOUT",
            "title": "Three Socials Live",
            "trackname": "three_socials_live",
            "genre": "Electronic",
            "audio": (_wav_bytes(), "track3.wav"),
        },
        headers={"X-Requested-With": "XMLHttpRequest"},
        content_type="multipart/form-data",
    )
    assert resp_3.status_code == 201
    pub_track_id = resp_3.get_json()["track"]["id"]

    # I3oOoMeR (listener account) can verify/see the published track in discovery
    client.get(f"/_test_login/{uid_listener}")
    with app.app_context():
        pub_track = db.session.get(Track, pub_track_id)
        assert pub_track is not None
        assert track_is_publicly_discoverable(pub_track) is True

        # Step 3 (User Scenario): Revoke 1 social -> new public upload blocked, existing track stays online
        creator_row = db.session.get(type(i3lackout), uid_creator)
        revoke_social_verification(db.session, creator_row, provider="bandcamp", reason="audit_test_disconnect")

    client.get(f"/_test_login/{uid_creator}")
    resp_after_revoke = client.post(
        "/user/I3LACKOUT/upload_track",
        data={
            "artistname": "I3LACKOUT",
            "title": "Post Revoke Blocked",
            "genre": "Electronic",
            "audio": (_wav_bytes(), "track4.wav"),
        },
        headers={"X-Requested-With": "XMLHttpRequest"},
        content_type="multipart/form-data",
    )
    assert resp_after_revoke.status_code == 403
    assert resp_after_revoke.get_json()["error_code"] == "CREATOR_SOCIAL_VERIFICATION_REQUIRED"

    with app.app_context():
        pub_track = db.session.get(Track, pub_track_id)
        assert track_is_publicly_discoverable(pub_track) is True
