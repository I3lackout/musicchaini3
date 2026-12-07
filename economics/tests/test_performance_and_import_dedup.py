from __future__ import annotations

import struct
import sys
import types
from datetime import datetime, timezone
from pathlib import Path

import pytest
from flask import Flask
from flask_login import LoginManager, login_user

import video_utils
from blockchain_models import Artist, Track, TrackBlock, User, db
from musicchain.core.track_soul_reducer import REDUCER_VERSION
from musicchain.models.triad_soul_store import ListenTriadEventRow, TrackSoulSnapshotRow
from routes.helpers.triad_helpers import (
    fetch_latest_listen_triad_events_batch,
    resolve_listener_names,
)
from routes.playtime.listen_commit_reducer import batch_load_or_reduce_track_soul_states
from utils.i3_promo import acquire_job_lock
from utils.track_media_helpers import (
    attach_external_import_metadata,
    compute_file_sha256,
    find_duplicate_audio_hash,
    find_duplicate_external_import,
    normalize_media_url,
    sync_track_metadata_across_chain,
)


def _mp4_atom(atom_type: bytes, payload: bytes = b"") -> bytes:
    size = 8 + len(payload)
    return struct.pack(">I4s", size, atom_type) + payload


class _UserStub:
    def __init__(self, user_id: int, username: str):
        self.id = user_id
        self.username = username
        self.is_authenticated = True
        self.is_active = True
        self.is_anonymous = False

    def get_id(self) -> str:
        return str(self.id)


@pytest.fixture()
def isolated_app(tmp_path):
    app = Flask(__name__)
    app.config.update(
        SQLALCHEMY_DATABASE_URI="sqlite:///:memory:",
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
        SECRET_KEY="perf-dedup-test",
        TESTING=True,
        UPLOAD_FOLDER=str(tmp_path),
    )
    db.init_app(app)
    login_manager = LoginManager(app)
    users = {1: _UserStub(1, "creator_one")}

    @login_manager.user_loader
    def load_user(user_id):
        return users.get(int(user_id))

    @app.route("/_test_login/<int:uid>")
    def _test_login(uid):
        login_user(users[uid])
        return "ok"

    with app.app_context():
        db.create_all()
        yield app
        db.session.remove()
        db.drop_all()


def test_mp4_has_faststart_and_zero_ffmpeg_copy(tmp_path, monkeypatch):
    fast_mp4 = tmp_path / "fast.mp4"
    slow_mp4 = tmp_path / "slow.mp4"
    fast_mp4.write_bytes(_mp4_atom(b"ftyp", b"isom") + _mp4_atom(b"moov", b"meta") + _mp4_atom(b"mdat", b"video"))
    slow_mp4.write_bytes(_mp4_atom(b"ftyp", b"isom") + _mp4_atom(b"mdat", b"video") + _mp4_atom(b"moov", b"meta"))

    assert video_utils._mp4_has_faststart(fast_mp4) is True
    assert video_utils._mp4_has_faststart(slow_mp4) is False

    monkeypatch.setattr(video_utils, "_can_copy_track_video", lambda _p: True)

    def _fail_subprocess(*_args, **_kwargs):
        raise AssertionError("ffmpeg should not be spawned when MP4 already has faststart")

    monkeypatch.setattr(video_utils.subprocess, "run", _fail_subprocess)

    out_mp4 = tmp_path / "out.mp4"
    video_utils.encode_track_video(fast_mp4, out_mp4)
    assert out_mp4.read_bytes() == fast_mp4.read_bytes()


def test_external_import_dedup_survives_title_edit_and_syncs_trackblock(isolated_app, tmp_path):
    with isolated_app.app_context():
        user = User(id=1, username="creator_one", email="c1@example.com", password_hash="pw")
        db.session.add(user)
        db.session.commit()

        artist = Artist(id=1, name="creator_one")
        db.session.add(artist)
        db.session.commit()

        audio_file = tmp_path / "ext_song.mp3"
        audio_file.write_bytes(b"ID3" + b"\x00" * 64 + b"audio-payload")
        fhash = compute_file_sha256(audio_file)

        import_url = "https://www.youtube.com/watch?v=dQw4w9WgXcQ&si=sharetoken&utm_source=web"
        canonical = normalize_media_url(import_url)
        assert canonical == "https://youtube.com/watch?v=dQw4w9WgXcQ"
        assert normalize_media_url("https://youtu.be/dQw4w9WgXcQ?t=12") == "https://youtube.com/watch?t=12&v=dQw4w9WgXcQ"

        trk = Track(
            id=1,
            user_id=user.id,
            artist_id=artist.id,
            artistname="creator_one",
            trackname="Original Imported Title",
            title="Original Imported Title",
            audio_filename="ext_song.mp3",
            track_image_filename="default_cover.jpg",
            genre="Imported",
            type="song",
            is_deleted=False,
        )
        attach_external_import_metadata(trk, import_url, canonical, file_hash=fhash, provider="youtube")
        db.session.add(trk)
        db.session.commit()

        blk = TrackBlock(
            track_id=trk.id,
            title="Original Imported Title",
            genre="Imported",
            artistname="creator_one",
            block_hash="hash_initial_1",
            nonce=trk.id,
        )
        db.session.add(blk)
        db.session.commit()

        # Simulate edit_track changing title, trackname, artist, genre, and classification.
        trk.artistname = "creator_one"
        trk.trackname = "Renamed Master Mix"
        trk.title = "Renamed Master Mix"
        trk.genre = "Techno"
        trk.set_classification({"subgenre": "Peak Time"})
        sync_track_metadata_across_chain(
            db.session,
            TrackBlock,
            Artist,
            trk,
            artistname="creator_one",
            trackname="Renamed Master Mix",
            title_form="Renamed Master Mix",
            genre="Techno",
        )
        db.session.commit()

        refreshed_blk = TrackBlock.query.filter_by(track_id=trk.id).one()
        assert refreshed_blk.title == "Renamed Master Mix"
        assert refreshed_blk.genre == "Techno"

        # Re-importing the same link (even via variant URL or after rename) must match existing track.
        dup_by_url = find_duplicate_external_import(
            db.session,
            Track,
            user.id,
            "https://youtube.com/watch?v=dQw4w9WgXcQ&fbclid=xyz",
        )
        dup_by_hash = find_duplicate_audio_hash(db.session, Track, user.id, fhash)
        assert dup_by_url is not None and dup_by_url.id == trk.id
        assert dup_by_hash is not None and dup_by_hash.id == trk.id


def test_batched_soul_snapshot_and_triad_event_queries(isolated_app):
    from musicchain.core.track_field_pressure_loader import resolve_as_of_date
    from routes.trackblockchain.blockchain_ui_helpers import build_soul_projections_for_trackblocks

    with isolated_app.app_context():
        u1 = User(id=1, username="listener_a", email="la@example.com", password_hash="pw")
        u2 = User(id=2, username="listener_b", email="lb@example.com", password_hash="pw")
        db.session.add_all([u1, u2])
        db.session.commit()

        t1 = Track(
            id=101,
            user_id=u1.id,
            artistname="listener_a",
            trackname="Track One",
            title="Track One",
            audio_filename="a.mp3",
            track_image_filename="default_cover.jpg",
            genre="House",
            type="song",
        )
        t2 = Track(
            id=102,
            user_id=u2.id,
            artistname="listener_b",
            trackname="Track Two",
            title="Track Two",
            audio_filename="b.mp3",
            track_image_filename="default_cover.jpg",
            genre="House",
            type="song",
        )
        db.session.add_all([t1, t2])
        db.session.commit()

        eval_day = resolve_as_of_date(None)
        db.session.add_all([
            TrackSoulSnapshotRow(
                id=1,
                track_id=t1.id,
                as_of=eval_day,
                reducer_version=REDUCER_VERSION,
                state={"track_id": t1.id, "as_of": str(eval_day)},
            ),
            TrackSoulSnapshotRow(
                id=2,
                track_id=t2.id,
                as_of=eval_day,
                reducer_version=REDUCER_VERSION,
                state={"track_id": t2.id, "as_of": str(eval_day)},
            ),
            ListenTriadEventRow(
                event_id="ev-1",
                track_id=t1.id,
                listener_id=u2.id,
                creator_id=u1.id,
                seconds=45.0,
                stabilizer=0.9,
                listener_is_founding=True,
                payload={"x": 1},
                genealogy={},
                committed_at=datetime.now(timezone.utc),
            ),
        ])
        db.session.commit()

        loaded_states = batch_load_or_reduce_track_soul_states(db.session, [t1.id, t2.id])
        assert set(loaded_states.keys()) == {t1.id, t2.id}

        events = fetch_latest_listen_triad_events_batch([t1.id, t2.id], per_track_limit=1)
        assert len(events[t1.id]) == 1
        assert events[t1.id][0]["listener_id"] == u2.id
        assert events[t2.id] == []

        names = resolve_listener_names([u2.id])
        assert names[u2.id] == "listener_b"

        blocks = [
            {"id": 1, "track_id": t1.id, "title": "Track One", "artistname": "listener_a"},
            {"id": 2, "track_id": t2.id, "title": "Track Two", "artistname": "listener_b"},
        ]
        per_track_totals = {t1.id: {}, t2.id: {}}
        soul_states_out = {}
        soul_by_track, _, _ = build_soul_projections_for_trackblocks(
            blocks,
            per_track_totals,
            soul_states_out=soul_states_out,
        )
        assert set(soul_states_out.keys()) == {t1.id, t2.id}
        assert set(soul_by_track.keys()) == {t1.id, t2.id}
        assert soul_by_track[t1.id]["recent_triads"][0]["creator"].startswith("listener_b listened to ")


def test_ki_district_generate_clip_rejects_overlapping_lock(isolated_app, monkeypatch):
    # Lightweight cloud venv does not bundle numpy/librosa; stub audio helpers if absent.
    try:
        import numpy  # noqa: F401
    except ModuleNotFoundError:
        stub_ai = types.ModuleType("utils.audio_intelligence")
        stub_ai.analyze_audio_file = lambda *_a, **_kw: {}
        stub_ai.analyze_track_model = lambda *_a, **_kw: {}
        monkeypatch.setitem(sys.modules, "utils.audio_intelligence", stub_ai)

        stub_ac = types.ModuleType("utils.audio_clipping")
        stub_ac.MOTION_STYLES = {"auto": "Auto", "spectrum": "Spectrum"}
        stub_ac.create_track_clip_package = lambda *_a, **_kw: {"success": True}
        stub_ac.render_track_video = lambda *_a, **_kw: "out.mp4"
        stub_ac.vault_clip_files = lambda *_a, **_kw: []
        monkeypatch.setitem(sys.modules, "utils.audio_clipping", stub_ac)

        stub_ic = types.ModuleType("utils.i3_canvas")
        stub_ic.STYLES = {"auto": "Auto"}
        stub_ic.CANVAS_STYLES = {"auto": "Auto"}
        stub_ic.apply_canvas_to_track = lambda *_a, **_kw: True
        stub_ic.generate_track_canvas = lambda *_a, **_kw: {}
        monkeypatch.setitem(sys.modules, "utils.i3_canvas", stub_ic)

    from blueprint_files.ki_district_bp import ki_district_bp

    if "ki_district" not in isolated_app.blueprints:
        isolated_app.register_blueprint(ki_district_bp, url_prefix="/ki-district")

    with isolated_app.app_context():
        u = User(id=1, username="creator_one", email="c1@example.com", password_hash="pw")
        db.session.add(u)
        db.session.commit()
        trk = Track(
            id=201,
            user_id=u.id,
            artistname="creator_one",
            trackname="Clip Track",
            title="Clip Track",
            audio_filename="clip.mp3",
            track_image_filename="default_cover.jpg",
            genre="Electro",
            type="song",
        )
        db.session.add(trk)
        db.session.commit()
        tid = trk.id

    client = isolated_app.test_client()
    client.get("/_test_login/1")

    # Simulate an active background i3_promo / clipping worker holding the track lock.
    lock = acquire_job_lock(tid)
    assert lock is not None
    try:
        resp = client.post(f"/ki-district/api/generate-clip/{tid}", json={"duration": 15, "style": "auto"})
        assert resp.status_code == 409
        assert resp.get_json()["status"] == "running"
    finally:
        lock.close()
