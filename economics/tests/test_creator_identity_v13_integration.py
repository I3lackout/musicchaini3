"""Creator Identity × Eligibility V1.3 — Unified verification, website fix & anti-abuse tests."""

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


def _build_v13_app(tmp_path: Path, *, gate_enabled: bool = True) -> Flask:
    db_file = tmp_path / "v13_identity_eligibility.db"
    upload_dir = tmp_path / "uploads"
    upload_dir.mkdir(parents=True, exist_ok=True)

    app = Flask(
        __name__,
        template_folder=str(ROOT_DIR / "templates"),
        static_folder=str(ROOT_DIR / "static"),
    )
    app.config.update(
        TESTING=True,
        SECRET_KEY="test-v13-secret",
        WTF_CSRF_ENABLED=False,
        SQLALCHEMY_DATABASE_URI=f"sqlite:///{db_file}",
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
        UPLOAD_FOLDER=str(upload_dir),
        SESSION_TYPE="filesystem",
        CREATOR_SOCIAL_GATE_V12_ENABLED=gate_enabled,
    )

    from extensions import db

    db.init_app(app)
    login_manager = LoginManager()
    login_manager.init_app(app)

    from blockchain_models import User
    from routes.growth.growth_routes import growth_bp
    from routes.identity.identity_routes import register_identity_routes
    from routes.scp.scp_complete import scp_bp
    from routes.upload.upload_track_bp import upload_track_bp
    from routes.upload.upload_track_handler import handle_upload_track

    @login_manager.user_loader
    def load_user(user_id: str):
        return db.session.get(User, int(user_id))

    @app.route("/_test_login/<int:uid>")
    def _test_login(uid: int):
        u = db.session.get(User, uid)
        assert u is not None
        login_user(u)
        return "ok", 200

    @app.route("/user/<username>/upload_track", methods=["GET", "POST"])
    def user_upload_track(username: str):
        return handle_upload_track(username)

    app.register_blueprint(growth_bp)
    app.register_blueprint(upload_track_bp)
    app.register_blueprint(scp_bp)
    register_identity_routes(app)
    return app


def _seed_v13_tables(app: Flask):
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
        TrackBlock,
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
    )
    from blockchain_transaction import BlockchainTransaction
    from extensions import db
    from migrations.creator_eligibility_v12 import upgrade as v12_upgrade
    from musicchain.growth.bootstrap import ensure_growth_schema
    from musicchain.models.growth_store import GrowthFunnelEventRow
    from musicchain.models.identity_chain_store import (
        CreatorAttestationRow,
        CreatorIdentityClaimRow,
        CreatorIdentityProofRow,
        CreatorIdentityRow,
    )

    with app.app_context():
        tables = [
            User.__table__,
            Artist.__table__,
            Track.__table__,
            TrackBlock.__table__,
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
            CreatorIdentityRow.__table__,
            CreatorIdentityClaimRow.__table__,
            CreatorIdentityProofRow.__table__,
            CreatorAttestationRow.__table__,
        ]
        db.metadata.create_all(bind=db.engine, tables=tables, checkfirst=True)
        ensure_growth_schema()
        v12_upgrade(db.engine)


def _create_creator(session, username: str, *, verified: bool = True, level2: bool = True, with_profile: bool = True):
    from blockchain_models import Artist, User, UserI3Profile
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

    user = User(
        username=username,
        email=f"{username}@example.com",
        name=username,
        email_verified=verified,
        is_verified=verified,
        is_active=True,
        fuel_balance=500.0,
        gas_balance=500.0,
        pinteraction_balance=50.0,
        tinteraction_balance=50.0,
        mccc_balance=500.0,
        created_at=utc_now_naive(),
    )
    user.set_password("CreatorPass123!")
    session.add(user)
    session.flush()
    if with_profile and level2:
        complete_creator_profile_step(
            session,
            user,
            artistname=username,
            genre="Electronic",
            biography="Independent creator bio",
            accept_guidelines=True,
        )
    else:
        if with_profile:
            user.artistname = username
            user.genre = "Electronic"
            user.biography = "Independent creator bio"
        if not session.query(UserI3Profile).filter_by(user_id=user.id).first():
            session.add(UserI3Profile(user_id=user.id, trust_score=65.0 if level2 else 10.0, membership_tier="Iron"))
        if not session.query(Artist).filter_by(username=username).first():
            session.add(Artist(name=username, username=username, genre="Electronic"))
        session.commit()
    return user


def test_legacy_five_verified_socials_reconcile_and_reject_invalid_proofs(tmp_path, monkeypatch):
    _install_optional_stubs(monkeypatch)
    monkeypatch.setattr("routes.upload.upload_track_handler._generate_waveform_image", lambda *a, **kw: False)
    monkeypatch.setattr("routes.upload.upload_track_handler._compute_track_length", lambda *a, **kw: None)

    app = _build_v13_app(tmp_path, gate_enabled=True)
    _seed_v13_tables(app)

    from blockchain_models import evaluate_membership_upgrade
    from datetime_utils import utc_now_naive
    from extensions import db
    from musicchain.core.eligibility_engine import evaluate_result
    from musicchain.growth.eligibility_v12 import (
        ERR_SOCIAL_VERIFICATION_REQUIRED,
        evaluate_creator_publishing_eligibility,
    )
    from musicchain.models.identity_chain_store import CreatorIdentityProofRow, CreatorIdentityRow

    with app.app_context():
        i3lackout = _create_creator(db.session, "I3LACKOUT", verified=True, level2=True)
        # Plain profile links alone do NOT qualify
        i3lackout.bandcamp = "https://i3lackout.bandcamp.com"
        i3lackout.spotify = "https://open.spotify.com/user/3123ylosxlkmqy2lzay46lddu35i"
        db.session.add(CreatorIdentityRow(user_id=i3lackout.id, challenge_token="MCI3-000031-2A304C", level=2, social_verified=True))

        trust_before = evaluate_result(i3lackout).trust_score
        xp_before = evaluate_membership_upgrade(i3lackout)["xp_requirement"]["total_xp"]
        now = utc_now_naive()

        # Seed the exact 5 verified social profiles shown on I3LACKOUT's Creator Identity page
        valid_proofs = [
            ("instagram", "https://www.instagram.com/ithreelackout/"),
            ("tiktok", "https://www.tiktok.com/@i3lackout5"),
            ("youtube", "https://www.youtube.com/@i3lackoutko367"),
            ("twitter", "https://x.com/I3lackout16746"),
            ("soundcloud", "https://soundcloud.com/user-725368592-910550547"),
        ]
        for plat, url in valid_proofs:
            db.session.add(
                CreatorIdentityProofRow(
                    user_id=i3lackout.id,
                    proof_type="social",
                    platform=plat,
                    proof_url=url,
                    status="verified",
                    verified_at=now - timedelta(days=1),
                    meta={"has_tag": True, "has_token": True, "haystack_len": 1200},
                )
            )
        # Plus failed & link_only rows that must NEVER count
        db.session.add(
            CreatorIdentityProofRow(
                user_id=i3lackout.id,
                proof_type="social",
                platform="facebook",
                proof_url="https://www.facebook.com/MichaIThreelackoutKo/",
                status="failed",
                verified_at=None,
                meta={"has_tag": False, "has_token": False},
            )
        )
        db.session.add(
            CreatorIdentityProofRow(
                user_id=i3lackout.id,
                proof_type="social",
                platform="mixcloud",
                proof_url="https://www.mixcloud.com/micha-ithreelackout-ko/",
                status="failed",
                verified_at=None,
                meta={"has_tag": False, "has_token": False},
            )
        )
        db.session.commit()

        dec = evaluate_creator_publishing_eligibility(db.session, i3lackout)
        assert dec.verified_social_count == 5
        assert set(dec.valid_providers) == {"instagram", "tiktok", "youtube", "x", "soundcloud"}
        assert dec.can_publish is True
        assert dec.state == "PUBLISHING_ELIGIBLE"

        # TrustLedger & XP MUST stay untouched
        assert evaluate_result(i3lackout).trust_score == trust_before
        assert evaluate_membership_upgrade(i3lackout)["xp_requirement"]["total_xp"] == xp_before

        uid_i3lackout = i3lackout.id

        # Now seed a second creator with ONLY invalid/stale/unverified proofs -> MUST stay blocked (<3)
        weak = _create_creator(db.session, "weak_creator", verified=True, level2=True)
        weak.instagram = "https://www.instagram.com/weak_artist"
        weak.tiktok = "https://www.tiktok.com/@weak_artist"
        # 1 valid proof
        db.session.add(
            CreatorIdentityProofRow(
                user_id=weak.id,
                proof_type="social",
                platform="youtube",
                proof_url="https://www.youtube.com/@weak_artist",
                status="verified",
                verified_at=now - timedelta(days=2),
                meta={"has_tag": True, "has_token": True},
            )
        )
        # 1 expired proof (> 90 days) -> must NOT qualify
        db.session.add(
            CreatorIdentityProofRow(
                user_id=weak.id,
                proof_type="social",
                platform="soundcloud",
                proof_url="https://soundcloud.com/weak_artist",
                status="verified",
                verified_at=now - timedelta(days=120),
                meta={"has_tag": True, "has_token": True},
            )
        )
        # 1 proof lacking challenge evidence -> must NOT qualify
        db.session.add(
            CreatorIdentityProofRow(
                user_id=weak.id,
                proof_type="social",
                platform="mixcloud",
                proof_url="https://www.mixcloud.com/weak_artist/",
                status="verified",
                verified_at=now - timedelta(days=1),
                meta={"has_tag": True, "has_token": False},
            )
        )
        # 1 duplicate external account already claimed by I3LACKOUT -> blocked cross-account!
        db.session.add(
            CreatorIdentityProofRow(
                user_id=weak.id,
                proof_type="social",
                platform="instagram",
                proof_url="https://www.instagram.com/ithreelackout/",
                status="verified",
                verified_at=now - timedelta(hours=3),
                meta={"has_tag": True, "has_token": True},
            )
        )
        db.session.commit()

        dec_weak = evaluate_creator_publishing_eligibility(db.session, weak)
        assert dec_weak.verified_social_count == 1
        assert dec_weak.valid_providers == ["youtube"]
        assert dec_weak.can_publish is False
        assert dec_weak.error_code == ERR_SOCIAL_VERIFICATION_REQUIRED
        uid_weak = weak.id

    c = app.test_client()
    # Both /api/identity/me and /api/creator/publishing-eligibility agree on I3LACKOUT == 5/3
    c.get(f"/_test_login/{uid_i3lackout}")
    id_me = c.get("/api/identity/me").get_json()
    pub_api = c.get("/api/creator/publishing-eligibility").get_json()
    assert id_me["publishing"]["verified_social_count"] == 5
    assert pub_api["verified_social_count"] == 5
    assert pub_api["can_publish"] is True

    # Public upload succeeds for I3LACKOUT
    up_ok = c.post(
        "/user/I3LACKOUT/upload_track",
        data={
            "artistname": "I3LACKOUT",
            "title": "Unified Five Socials Track",
            "trackname": "unified_five_track",
            "genre": "Electronic",
            "audio": (_wav_bytes(), "five.wav"),
        },
        headers={"X-Requested-With": "XMLHttpRequest"},
        content_type="multipart/form-data",
    )
    assert up_ok.status_code == 201

    # weak_creator is denied on ALL public upload paths
    c.get(f"/_test_login/{uid_weak}")
    assert c.post(
        "/user/weak_creator/upload_track",
        data={"artistname": "weak_creator", "title": "Blocked", "genre": "Electronic", "audio": (_wav_bytes(), "w.wav")},
        headers={"X-Requested-With": "XMLHttpRequest"},
        content_type="multipart/form-data",
    ).status_code == 403
    assert c.post(
        "/upload/process",
        data={"artist": "weak_creator", "title": "Blocked", "genre": "Electronic", "audio_file": (_wav_bytes(), "w2.wav")},
        content_type="multipart/form-data",
    ).status_code == 403
    assert c.post(
        "/scp/streaming/upload-to-musicchain",
        json={"filename": "none.mp4", "track_info": {"artist": "weak_creator", "title": "SCP"}},
    ).status_code == 403


def test_revocation_sync_legacy_vs_v12_challenge_and_security_token_isolation(tmp_path, monkeypatch):
    _install_optional_stubs(monkeypatch)
    monkeypatch.setattr("routes.upload.upload_track_handler._generate_waveform_image", lambda *a, **kw: False)
    monkeypatch.setattr("routes.upload.upload_track_handler._compute_track_length", lambda *a, **kw: None)

    app = _build_v13_app(tmp_path, gate_enabled=True)
    _seed_v13_tables(app)

    from blockchain_models import Track
    from extensions import db
    from musicchain.growth.eligibility_v12 import evaluate_creator_publishing_eligibility
    from musicchain.growth.service import track_is_publicly_discoverable
    from musicchain.growth.social_verification import (
        SocialVerificationError,
        confirm_social_verification,
        initiate_social_verification,
        revoke_social_verification,
    )
    from musicchain.identity.creator_identity import _social_proof_matches, recompute_identity
    from musicchain.models.identity_chain_store import (
        CreatorAttestationRow,
        CreatorIdentityClaimRow,
        CreatorIdentityProofRow,
        CreatorIdentityRow,
    )

    with app.app_context():
        creator = _create_creator(db.session, "sync_creator", verified=True, level2=True)
        attacker = _create_creator(db.session, "token_stealer", verified=True, level2=True)
        db.session.add(CreatorIdentityRow(user_id=creator.id, challenge_token="MCI3-000099-AAAAAA"))
        db.session.add(CreatorIdentityRow(user_id=attacker.id, challenge_token="MCI3-000100-BBBBBB"))
        db.session.commit()

        # Legacy token security bug fix: attacker CANNOT pass with creator's MCI3 token!
        assert _social_proof_matches("#MusicChainVerify MCI3-000099-AAAAAA", "MCI3-000100-BBBBBB")["verified"] is False
        assert _social_proof_matches("#MusicChainVerify MCI3-000099-AAAAAA", "MCI3-000099-AAAAAA")["verified"] is True

        # creator verifies 1 provider via legacy MCI3 token compatibility inside V1.2/V1.3 challenge confirm,
        # 2 others via V1.2 MC3-SOC tokens -> reaches 3/3!
        ch1 = initiate_social_verification(db.session, creator, provider="youtube", profile_url="https://youtube.com/@sync_creator")
        confirm_social_verification(
            db.session,
            creator,
            challenge_id=ch1["challenge_id"],
            verifier_fn=lambda *a: "#MusicChainVerify MCI3-000099-AAAAAA",  # own legacy token accepted
        )
        # Attacker CANNOT confirm using creator's MCI3 token
        ch_atk = initiate_social_verification(db.session, attacker, provider="youtube", profile_url="https://youtube.com/@token_stealer")
        try:
            confirm_social_verification(
                db.session,
                attacker,
                challenge_id=ch_atk["challenge_id"],
                verifier_fn=lambda *a: "#MusicChainVerify MCI3-000099-AAAAAA",
            )
            assert False, "Attacker must not verify using another user's MCI3 token"
        except SocialVerificationError as exc:
            assert exc.code == "proof_not_found"

        for prov, url in (("bandcamp", "https://synccreator.bandcamp.com"), ("mixcloud", "https://mixcloud.com/synccreator")):
            ch = initiate_social_verification(db.session, creator, provider=prov, profile_url=url)
            confirm_social_verification(
                db.session,
                creator,
                challenge_id=ch["challenge_id"],
                verifier_fn=lambda *a, c=ch["challenge_code"]: f"#MusicChainVerify {c}",
            )

        dec3 = evaluate_creator_publishing_eligibility(db.session, creator)
        assert dec3.verified_social_count == 3
        assert dec3.can_publish is True

        # Seed existing public track
        pub_track = Track(
            user_id=creator.id,
            artist_id=creator.id,
            artistname=creator.username,
            trackname="stays_online",
            title="Stays Online",
            audio_filename="stay.wav",
            track_image_filename="default.jpg",
            genre="Electronic",
            is_deleted=False,
        )
        db.session.add(pub_track)
        db.session.commit()

        # Check Identity Pressure preserved when recomputing identity
        models = {
            "User": type(creator),
            "Track": Track,
            "TransactionModel": None,
            "CreatorIdentityRow": CreatorIdentityRow,
            "CreatorIdentityClaimRow": CreatorIdentityClaimRow,
            "CreatorIdentityProofRow": CreatorIdentityProofRow,
            "CreatorAttestationRow": CreatorAttestationRow,
        }
        ident_before = recompute_identity(db.session, creator.id, models)
        assert ident_before["identity_pressure"] > 0

        # Revoke 1 social -> synced into CreatorIdentityProofRow AND drops eligibility to 2/3 (blocks new publish)
        revoke_social_verification(db.session, creator, provider="mixcloud", reason="user_disconnected")
        dec2 = evaluate_creator_publishing_eligibility(db.session, creator)
        assert dec2.verified_social_count == 2
        assert dec2.can_publish is False
        assert dec2.state == "PUBLISHING_RESTRICTED"

        mc_legacy = CreatorIdentityProofRow.query.filter_by(user_id=creator.id, platform="mixcloud").first()
        assert mc_legacy is not None
        assert mc_legacy.status == "revoked"
        assert track_is_publicly_discoverable(pub_track) is True


def test_website_verification_fixes_http_musicchaini3_profile_and_external_https_redirect(tmp_path, monkeypatch):
    _install_optional_stubs(monkeypatch)
    app = _build_v13_app(tmp_path, gate_enabled=True)
    _seed_v13_tables(app)

    from extensions import db
    from musicchain.identity.creator_identity import (
        _assert_safe_public_fetch_url,
        _proof_status_for_slot,
        verify_website_proof,
    )
    from musicchain.models.identity_chain_store import CreatorIdentityProofRow, CreatorIdentityRow

    with app.app_context():
        i3lackout = _create_creator(db.session, "I3LACKOUT", verified=True, level2=True)
        other = _create_creator(db.session, "I3oOoMeR", verified=True, level2=True)
        # Reproduce exact broken state from screenshot: User.website = http://musicchaini3.com/user/I3LACKOUT
        i3lackout.website = "http://musicchaini3.com/user/I3LACKOUT"
        db.session.add(CreatorIdentityRow(user_id=i3lackout.id, challenge_token="MCI3-000031-2A304C"))
        db.session.add(CreatorIdentityRow(user_id=other.id, challenge_token="MCI3-000032-OTHER9"))
        db.session.add(
            CreatorIdentityProofRow(
                user_id=i3lackout.id,
                proof_type="website",
                proof_url="http://musicchaini3.com/user/I3LACKOUT",
                status="failed",
            )
        )
        db.session.commit()

        uid_creator = i3lackout.id
        models = {
            "User": type(i3lackout),
            "CreatorIdentityRow": CreatorIdentityRow,
            "CreatorIdentityProofRow": CreatorIdentityProofRow,
        }

        # Another user's profile MUST NOT auto-verify via hosted self-proof!
        called_urls = []

        def _mock_fetch(url, **kw):
            _assert_safe_public_fetch_url(url)
            called_urls.append(url)
            if "myband-external.org" in url:
                if url.startswith("http://"):
                    return "<html><body>Redirect notice without meta</body></html>"
                return "<html><head>\n<meta name='musicchain-proof'\n content='MCI3-000031-2A304C'>\n</head></html>"
            return "<html><head></head><body>Login required</body></html>"

        monkeypatch.setattr("musicchain.identity.creator_identity._safe_fetch_html", _mock_fetch)

        res_other = verify_website_proof(db.session, uid_creator, "https://musicchaini3.com/user/I3oOoMeR", models)
        assert res_other["verified"] is False
        assert called_urls[-1] == "https://musicchaini3.com/user/I3oOoMeR"

        # External HTTP->HTTPS fallback with multiline/single-quote meta tag succeeds
        res_ext = verify_website_proof(db.session, uid_creator, "http://myband-external.org", models)
        assert res_ext["verified"] is True
        assert res_ext["proof_url"] == "https://myband-external.org"

    client = app.test_client()
    client.get(f"/_test_login/{uid_creator}")

    # Clicking Verify on the existing http://musicchaini3.com/user/I3LACKOUT website succeeds & upgrades to https://!
    resp_web = client.post(
        "/api/identity/proof/website",
        json={"url": "http://musicchaini3.com/user/I3LACKOUT"},
    )
    assert resp_web.status_code == 200
    data_web = resp_web.get_json()
    assert data_web["ok"] is True
    assert data_web["verification"]["verified"] is True
    assert data_web["verification"]["proof_url"] == "https://musicchaini3.com/user/I3LACKOUT"

    # Option A hosted proof canonicalizes https:// (never saves plain http://)
    resp_hosted = client.post("/api/identity/proof/hosted", json={"save_website": True})
    assert resp_hosted.status_code == 200
    assert resp_hosted.get_json()["verification"]["verified"] is True

    with app.app_context():
        creator_row = db.session.get(type(i3lackout), uid_creator)
        assert not creator_row.website.startswith("http://musicchaini3.com")
        proofs = CreatorIdentityProofRow.query.filter_by(user_id=uid_creator, proof_type="website").all()
        slot_state = _proof_status_for_slot(
            proof_type="website",
            platform="website",
            proof_url="http://musicchaini3.com/user/I3LACKOUT",
            proofs=proofs,
        )
        assert slot_state["verified"] is True
        assert slot_state["status"] == "verified"

    # SSRF private targets remain rejected
    ssrf_resp = client.post("/api/identity/proof/website", json={"url": "http://169.254.169.254/latest/meta-data"})
    assert ssrf_resp.status_code == 400
