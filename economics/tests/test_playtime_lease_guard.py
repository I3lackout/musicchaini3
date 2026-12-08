"""Regression tests for the playtime playback-lease guard and TV reward policy.

These lock in the fix for silent playtime loss "since I3TV+":
  * Desktop/legacy clients that send no browser_id are grandfathered as
    ephemeral listeners (allowed, but never hold or steal the exclusive lease).
  * Identified clients still arbitrate the exclusive lease (takeover + expiry).
  * Remote controllers never commit listening rewards or hold a listener lease.
  * TV listening rewards are ON by default yet honor an explicit disable.
  * Replay/idempotency and the TV write-path allow-list are preserved.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from routes.playtime import listening_routes as lr


@pytest.fixture(autouse=True)
def _reset_lease_state(monkeypatch):
    lr._playback_browser_leases.clear()
    monkeypatch.delenv("TV_PLAYTIME_REWARDS_ENABLED", raising=False)
    yield
    lr._playback_browser_leases.clear()


def _guard(app, payload, uid=1):
    with app.test_request_context("/track/1/playtime", method="POST", json=payload):
        return lr.enforce_playtime_request_guard(uid, {**payload, "track_id": 1})


def _lease(uid=1):
    return lr._playback_browser_leases.get(uid)


def test_legacy_client_without_browser_id_is_grandfathered(app):
    assert _guard(app, {"browser_id": "device-A", "current_playtime": 10}) is None
    assert _lease()["browser_id"] == "device-A"

    # Id-less legacy client (desktop library.js pre-rollout / shipped Android)
    # is allowed even while device-A holds the lease, and must not steal it.
    assert _guard(app, {"current_playtime": 5}) is None
    assert _lease()["browser_id"] == "device-A"


def test_identified_client_can_take_over_lease(app):
    assert _guard(app, {"browser_id": "device-A"}) is None
    assert _guard(app, {"browser_id": "device-B"}) is None
    assert _lease()["browser_id"] == "device-B"


def test_remote_controller_never_commits_or_holds_lease(app):
    assert _guard(app, {"browser_id": "device-A"}) is None
    resp = _guard(app, {"browser_id": "remote-1", "role": "remote_controller"})
    assert resp is not None
    body, status = resp
    assert status == 200
    assert body.get_json()["lease_rejected"] is True
    assert _lease()["browser_id"] == "device-A"


def test_idless_remote_controller_still_rejected(app):
    resp = _guard(app, {"role": "remote_controller"})
    assert resp is not None
    assert resp[1] == 200
    assert resp[0].get_json()["lease_rejected"] is True


def test_expired_lease_allows_other_identified_client(app):
    now = datetime.now(timezone.utc)
    lr._playback_browser_leases[1] = {
        "browser_id": "device-A",
        "ts": (now - timedelta(seconds=lr._PLAYBACK_LEASE_TTL_SECONDS + 10)).timestamp(),
        "device_kind": "web",
    }
    assert _guard(app, {"browser_id": "device-B"}) is None
    assert _lease()["browser_id"] == "device-B"


def test_tv_rewards_enabled_by_default(app):
    app.config.pop("TV_PLAYTIME_REWARDS_ENABLED", None)
    assert _guard(app, {"device_kind": "tv", "browser_id": "tv-1"}) is None


def test_i3tv_browser_id_classified_as_tv_and_enabled(app):
    # i3TV+ commits carry no device_kind; the i3tv- client id must classify them.
    app.config.pop("TV_PLAYTIME_REWARDS_ENABLED", None)
    assert _guard(app, {"browser_id": "i3tv-abc-123"}) is None


def test_i3tv_browser_id_respects_tv_disable(app):
    app.config["TV_PLAYTIME_REWARDS_ENABLED"] = False
    try:
        resp = _guard(app, {"browser_id": "i3tv-abc-123"})
        assert resp is not None
        assert resp[1] == 403
        assert resp[0].get_json()["tv_rewards_disabled"] is True
    finally:
        app.config.pop("TV_PLAYTIME_REWARDS_ENABLED", None)


def test_tv_rewards_env_disable_is_respected(app, monkeypatch):
    app.config.pop("TV_PLAYTIME_REWARDS_ENABLED", None)
    monkeypatch.setenv("TV_PLAYTIME_REWARDS_ENABLED", "0")
    resp = _guard(app, {"device_kind": "tv", "browser_id": "tv-1"})
    assert resp is not None
    body, status = resp
    assert status == 403
    assert body.get_json()["tv_rewards_disabled"] is True


def test_tv_rewards_explicit_config_disable_is_respected(app):
    app.config["TV_PLAYTIME_REWARDS_ENABLED"] = False
    try:
        resp = _guard(app, {"device_kind": "tv", "browser_id": "tv-1"})
        assert resp is not None
        assert resp[1] == 403
        assert resp[0].get_json()["tv_rewards_disabled"] is True
    finally:
        app.config.pop("TV_PLAYTIME_REWARDS_ENABLED", None)


def test_replay_dedup_preserved():
    now = datetime.now(timezone.utc)
    replay = SimpleNamespace(
        last_committed_at=now - timedelta(seconds=2),
        paused_pending_playtime=0.0,
        last_listen_at=now,
    )
    assert lr.is_duplicate_playtime_commit(replay, now, 0.0, False) is True

    fresh = SimpleNamespace(
        last_committed_at=now - timedelta(seconds=20),
        paused_pending_playtime=0.0,
        last_listen_at=now,
    )
    assert lr.is_duplicate_playtime_commit(fresh, now, 5.0, True) is False


def test_tv_pipeline_write_path_allowlist():
    from routes.auth.tv_pipeline_routes import WRITE_PATH

    assert WRITE_PATH.fullmatch("/track/17/playtime") is not None
    assert WRITE_PATH.fullmatch("/api/listening/playback-lease") is not None
    assert WRITE_PATH.fullmatch("/track/17/playtime/extra") is None
    assert WRITE_PATH.fullmatch("/admin/secret") is None
