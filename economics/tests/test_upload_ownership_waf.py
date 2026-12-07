from __future__ import annotations

import sys
import types
from types import SimpleNamespace

import pytest
from flask import Flask, jsonify
from flask_login import LoginManager

from blockchain_models import BannedIP, SecurityEvent, User, db
from musicchain.models.identity_chain_store import CreatorIdentityProofRow
from musicchain.security.upload_ownership_guard import (
    OwnershipViolationError,
    check_external_url_preflight,
    verify_artistname_matches_user,
    verify_extracted_media_ownership,
)
from security_waf import register_waf
from utils.external_audio_import import download_external_audio


class _SessionUser:
    def __init__(self, user_id: int, username: str, *, is_admin: bool = False):
        self.id = user_id
        self.username = username
        self.is_admin = is_admin
        self.is_authenticated = True
        self.is_active = True
        self.is_anonymous = False

    def get_id(self) -> str:
        return str(self.id)


@pytest.fixture()
def waf_app():
    app = Flask(__name__)
    app.config.update(
        SQLALCHEMY_DATABASE_URI="sqlite:///:memory:",
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
        SECRET_KEY="upload-ownership-waf-test",
        TESTING=True,
    )
    db.init_app(app)

    login_manager = LoginManager(app)
    users = {
        "1": _SessionUser(1, "I3oOoMeR", is_admin=True),
        "2": _SessionUser(2, "OtherArtist", is_admin=False),
    }

    @login_manager.user_loader
    def load_user(user_id):
        return users.get(str(user_id))

    @app.route("/user/<username>/upload_track", methods=["GET", "POST"])
    def upload_track(username):
        return jsonify({"ok": True, "username": username}), 200

    @app.route("/media/host", methods=["POST"])
    def media_host():
        return jsonify({"ok": True}), 200

    @app.route("/scp/streaming/download", methods=["POST"])
    def scp_streaming_download():
        return jsonify({"ok": True}), 200

    @app.route("/upload/process", methods=["POST"])
    def upload_process():
        return jsonify({"ok": True}), 200

    @app.route("/edit_track", methods=["POST"])
    def edit_track():
        return jsonify({"ok": True}), 200

    register_waf(app)

    with app.app_context():
        tables = [
            User.__table__,
            SecurityEvent.__table__,
            BannedIP.__table__,
            CreatorIdentityProofRow.__table__,
        ]
        db.metadata.create_all(bind=db.engine, tables=tables)
        yield app
        db.session.remove()
        db.metadata.drop_all(bind=db.engine, tables=tables)


def _login(client, user_id: str = "1"):
    with client.session_transaction() as sess:
        sess["_user_id"] = user_id
        sess["_fresh"] = True


def test_artistname_must_match_username():
    user = SimpleNamespace(id=1, username="I3oOoMeR")
    assert verify_artistname_matches_user("", user).allowed is True
    assert verify_artistname_matches_user("I3oOoMeR", user).allowed is True
    assert verify_artistname_matches_user("i3ooomer", user).allowed is True

    blocked = verify_artistname_matches_user("deadmau5", user)
    assert blocked.allowed is False
    assert blocked.status_code == 403
    assert blocked.reason == "spoofed_artistname"


def test_preflight_allows_own_handles_and_blocks_other_artists(waf_app):
    with waf_app.app_context():
        user = SimpleNamespace(id=1, username="I3oOoMeR", soundcloud="https://soundcloud.com/tiesto")

        # Matching username handle is allowed
        assert check_external_url_preflight("https://soundcloud.com/i3ooomer/my-song", user, session=db.session).allowed
        assert check_external_url_preflight("https://i3ooomer.bandcamp.com/track/demo", user, session=db.session).allowed
        assert check_external_url_preflight("https://www.mixcloud.com/I3oOoMeR/live-set/", user, session=db.session).allowed
        assert check_external_url_preflight("https://www.tiktok.com/@i3ooomer/video/123", user, session=db.session).allowed
        assert check_external_url_preflight("https://www.youtube.com/@I3oOoMeR", user, session=db.session).allowed
        assert check_external_url_preflight("https://x.com/i3ooomer/status/99", user, session=db.session).allowed

        # Other artist URLs are blocked — even if put into unverified user.soundcloud!
        for bad_url in (
            "https://soundcloud.com/tiesto/adagio",
            "https://otherartist.bandcamp.com/track/stolen",
            "https://www.mixcloud.com/otherdj/mix/",
            "https://www.tiktok.com/@someoneelse/video/55",
            "https://www.youtube.com/@OtherCreator",
            "https://x.com/otherperson/status/123",
            "https://audius.co/somebodyelse/track",
        ):
            res = check_external_url_preflight(bad_url, user, session=db.session)
            assert res.allowed is False, f"Expected block for {bad_url}"
            assert res.status_code == 403
            assert res.reason == "external_url_creator_mismatch"


def test_preflight_blocks_ssrf_and_self_domain(waf_app):
    with waf_app.app_context():
        user = SimpleNamespace(id=1, username="I3oOoMeR")

        for restricted in (
            "http://127.0.0.1:5000/secret.mp3",
            "http://169.254.169.254/latest/meta-data/",
            "http://localhost/audio.mp3",
            "http://10.0.0.5/internal.wav",
            "file:///etc/passwd",
        ):
            res = check_external_url_preflight(restricted, user, session=db.session)
            assert res.allowed is False
            assert res.reason == "ssrf_or_invalid_url"

        # Even if user has a hosted MusicChain website proof, musicchain.de cannot be imported
        db.session.add(
            CreatorIdentityProofRow(
                id=1,
                user_id=1,
                proof_type="website",
                proof_url="https://musicchain.de/user/I3oOoMeR",
                platform="website",
                status="verified",
            )
        )
        db.session.commit()

        self_res = check_external_url_preflight(
            "https://musicchain.de/tracks/42",
            user,
            session=db.session,
            request_host="musicchain.de",
        )
        assert self_res.allowed is False
        assert self_res.reason == "self_domain_import_blocked"


def test_verified_identity_proof_authorizes_alternate_handle(waf_app):
    with waf_app.app_context():
        user = SimpleNamespace(id=1, username="I3oOoMeR")

        # Pending proof must NOT authorize
        db.session.add(
            CreatorIdentityProofRow(
                id=1,
                user_id=1,
                proof_type="social",
                proof_url="https://soundcloud.com/boomer-pending",
                platform="soundcloud",
                status="pending",
            )
        )
        # Verified social + verified personal website proof DO authorize
        db.session.add(
            CreatorIdentityProofRow(
                id=2,
                user_id=1,
                proof_type="social",
                proof_url="https://soundcloud.com/boomer-official",
                platform="soundcloud",
                status="verified",
            )
        )
        db.session.add(
            CreatorIdentityProofRow(
                id=3,
                user_id=1,
                proof_type="website",
                proof_url="https://boomer-beats.example.org",
                platform="website",
                status="verified",
            )
        )
        db.session.commit()

        assert check_external_url_preflight(
            "https://soundcloud.com/boomer-pending/track", user, session=db.session
        ).allowed is False

        assert check_external_url_preflight(
            "https://soundcloud.com/boomer-official/track", user, session=db.session
        ).allowed is True

        assert check_external_url_preflight(
            "https://boomer-beats.example.org/tracks/master.mp3", user, session=db.session
        ).allowed is True


def test_metadata_phase2_blocks_opaque_other_artist_and_prevents_substring_bypass(waf_app):
    with waf_app.app_context():
        user = SimpleNamespace(id=1, username="I3oOoMeR")

        # YouTube watch URL passes preflight (opaque), then fails Phase 2 metadata check
        pre = check_external_url_preflight("https://www.youtube.com/watch?v=dQw4w9WgXcQ", user, session=db.session)
        assert pre.allowed is True

        # Even if video title mentions I3oOoMeR, uploader/channel is another artist -> blocked!
        verdict = verify_extracted_media_ownership(
            "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
            {
                "title": "I3oOoMeR - Remix",
                "uploader": "Other Channel",
                "uploader_id": "@OtherChannel",
                "uploader_url": "https://www.youtube.com/@OtherChannel",
                "webpage_url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
            },
            user,
            session=db.session,
        )
        assert verdict.allowed is False
        assert verdict.reason == "external_metadata_creator_mismatch"

        # Shortlink resolving to another artist's SoundCloud page -> blocked!
        short_verdict = verify_extracted_media_ownership(
            "https://on.soundcloud.com/abc123",
            {
                "title": "Stolen",
                "uploader": "Someone",
                "webpage_url": "https://soundcloud.com/someoneelse/stolen",
            },
            user,
            session=db.session,
        )
        assert short_verdict.allowed is False

        # Substring collision check: username "dj" must NOT match "dj_tiesto"
        dj_user = SimpleNamespace(id=99, username="dj")
        sub_verdict = verify_extracted_media_ownership(
            "https://www.youtube.com/watch?v=123",
            {
                "title": "Track",
                "uploader": "dj_tiesto",
                "uploader_id": "@dj_tiesto",
            },
            dj_user,
            session=db.session,
        )
        assert sub_verdict.allowed is False

        # Own YouTube channel -> allowed!
        own_verdict = verify_extracted_media_ownership(
            "https://www.youtube.com/watch?v=mine123",
            {
                "title": "My Track",
                "uploader": "I3oOoMeR",
                "uploader_id": "@I3oOoMeR",
                "uploader_url": "https://www.youtube.com/@I3oOoMeR",
            },
            user,
            session=db.session,
        )
        assert own_verdict.allowed is True


def test_download_external_audio_never_downloads_when_metadata_fails(monkeypatch, tmp_path):
    calls = []

    class FakeYoutubeDL:
        def __init__(self, opts):
            self.opts = opts

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def extract_info(self, url, download=True):
            calls.append((url, download))
            return {
                "title": "Other Artist Song",
                "uploader": "OtherArtist",
                "uploader_id": "@OtherArtist",
                "uploader_url": "https://www.youtube.com/@OtherArtist",
                "webpage_url": "https://www.youtube.com/watch?v=xyz",
            }

    fake_yt_dlp = types.ModuleType("yt_dlp")
    fake_yt_dlp.YoutubeDL = FakeYoutubeDL
    monkeypatch.setitem(sys.modules, "yt_dlp", fake_yt_dlp)

    user = SimpleNamespace(id=1, username="I3oOoMeR")
    with pytest.raises(OwnershipViolationError):
        download_external_audio("https://www.youtube.com/watch?v=xyz", str(tmp_path), user=user)

    # Only download=False probe happened; download=True was NEVER called!
    assert calls == [("https://www.youtube.com/watch?v=xyz", False)]


def test_waf_blocks_cross_username_and_foreign_imports_for_i3ooomer(waf_app):
    client = waf_app.test_client()
    _login(client, "1")

    # 1. I3oOoMeR cannot access or post to someone else's /upload_track route
    resp_get = client.get("/user/OtherArtist/upload_track")
    assert resp_get.status_code == 403

    resp_post = client.post("/user/OtherArtist/upload_track", data={"title": "Test"})
    assert resp_post.status_code == 403

    # 2. I3oOoMeR cannot tamper with artistname field (local or import)
    resp_spoof = client.post(
        "/user/I3oOoMeR/upload_track",
        json={"title": "My Track", "artistname": "OtherArtist"},
    )
    assert resp_spoof.status_code == 403
    assert resp_spoof.get_json()["waf_blocked"] is True

    resp_spoof_import = client.post(
        "/user/I3oOoMeR/upload_track",
        json={"media_url": "https://soundcloud.com/i3ooomer/ok", "artistname": "OtherArtist"},
    )
    assert resp_spoof_import.status_code == 403

    # 3. I3oOoMeR cannot import another artist's URL (JSON -> 403, HTML form -> flashed redirect)
    resp_json_foreign = client.post(
        "/user/I3oOoMeR/upload_track",
        json={"media_url": "https://soundcloud.com/otherartist/track"},
    )
    assert resp_json_foreign.status_code == 403
    assert resp_json_foreign.get_json()["reason"] == "external_url_creator_mismatch"

    resp_html_foreign = client.post(
        "/user/I3oOoMeR/upload_track",
        data={"media_url": "https://soundcloud.com/otherartist/track"},
    )
    assert resp_html_foreign.status_code == 302
    assert "/user/I3oOoMeR/upload_track" in resp_html_foreign.location

    # 4. /media/host, /scp/streaming/download, /upload/process, /edit_track also enforce WAF
    assert client.post("/media/host", json={"url": "https://otherartist.bandcamp.com/track/x"}).status_code == 403
    assert client.post("/scp/streaming/download", json={"url": "https://soundcloud.com/otherartist/x"}).status_code == 403
    assert client.post("/upload/process", data={"artist": "OtherArtist", "title": "x"}).status_code == 403
    assert client.post("/edit_track", data={"artistname": "OtherArtist", "title": "x"}).status_code == 403

    # 5. SecurityEvents were logged by WAF
    with waf_app.app_context():
        events = SecurityEvent.query.all()
        assert len(events) >= 7
        assert any("WAF UploadOwnership" in e.reason for e in events)

    # 6. Own import / own artistname passes WAF cleanly
    resp_ok = client.post(
        "/user/I3oOoMeR/upload_track",
        json={"media_url": "https://soundcloud.com/i3ooomer/my-track", "artistname": "I3oOoMeR"},
    )
    assert resp_ok.status_code == 200
