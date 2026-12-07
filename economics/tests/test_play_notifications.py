from __future__ import annotations

from types import SimpleNamespace

import pytest

from routes.helpers import play_notifications as pn
from routes.helpers.notification_channels import (
    NOTIF_TYPE_TITLES,
    notification_channel,
    notification_direction,
)
from routes.helpers.notification_preferences import (
    CURATED_DEFAULTS,
    NOTIF_TYPE_TO_PREF,
    notif_type_pref_key,
)


@pytest.fixture()
def captured_notifs(monkeypatch):
    staged: list[dict] = []

    def fake_recent(*_args, **_kwargs):
        return False

    def fake_stage(
        _session,
        *,
        user_id,
        track_id,
        notif_type,
        message,
        message2=None,
        group_key=None,
        pentablock_hash=None,
    ):
        item = {
            "user_id": user_id,
            "track_id": track_id,
            "notif_type": notif_type,
            "message": message,
            "message2": message2,
            "group_key": group_key,
            "pentablock_hash": pentablock_hash,
        }
        staged.append(item)
        return SimpleNamespace(**item)

    monkeypatch.setattr(pn, "_recent_notif_exists", fake_recent)
    monkeypatch.setattr(pn, "stage_notification", fake_stage)
    return staged


def test_new_notif_types_have_enabled_pref_defaults_and_titles():
    expected_types = (
        "playtime_own",
        "ad_view",
        "ad_playtime_own",
        "ad_rated",
        "aia_exchange",
        "live_watch",
        "live_playtime_own",
        "live_love",
        "live_boost",
        "live_tip",
    )
    for notif_type in expected_types:
        pref_key = notif_type_pref_key(notif_type)
        assert notif_type in NOTIF_TYPE_TO_PREF
        assert pref_key is not None
        assert CURATED_DEFAULTS.get(pref_key) is True
        assert notif_type in NOTIF_TYPE_TITLES
        assert notification_channel(notif_type) == "messages"


def test_notify_track_own_play(captured_notifs):
    track = SimpleNamespace(id=42, title="Cast Away [Remix]")
    ok = pn.notify_track_own_play(
        listener_id=7,
        track=track,
        listener_rewards={"mccc": 0.1, "fuel": 0.2, "gas": 0.3},
    )
    assert ok is True
    assert len(captured_notifs) == 1
    n = captured_notifs[0]
    assert n["user_id"] == 7
    assert n["track_id"] == 42
    assert n["notif_type"] == "playtime_own"
    assert "Cast Away [Remix]" in n["message"]
    assert "McCC" in n["message2"]


def test_notify_ad_view_play_sends_creator_and_own_play(captured_notifs):
    viewer = SimpleNamespace(id=10, username="alice")
    advertiser = SimpleNamespace(user_id=20)
    campaign = SimpleNamespace(id=5, title="Spring Promo")

    count = pn.notify_ad_view_play(
        viewer=viewer,
        campaign=campaign,
        advertiser=advertiser,
        seconds_viewed=18.4,
        gross_rewards={"mccc": 0.5, "fuel": 0.1, "gas": 0.2},
        aia_points=3.5,
        pentablock_hash="abc123",
    )
    assert count == 2
    by_type = {item["notif_type"]: item for item in captured_notifs}
    assert by_type["ad_view"]["user_id"] == 20
    assert by_type["ad_view"]["pentablock_hash"] == "abc123"
    assert "alice" in by_type["ad_view"]["message"]
    assert by_type["ad_playtime_own"]["user_id"] == 10
    assert "Spring Promo" in by_type["ad_playtime_own"]["message"]
    assert "+3.50 AIA" in by_type["ad_playtime_own"]["message2"]


def test_notify_ad_rating_and_aia_exchange(captured_notifs):
    rater = SimpleNamespace(id=11, username="bob")
    advertiser = SimpleNamespace(user_id=22)
    campaign = SimpleNamespace(id=8, title="Summer Ad")

    assert pn.notify_ad_rating(
        rater=rater,
        campaign=campaign,
        advertiser=advertiser,
        rating=5,
        comment="Great beat!",
    )
    assert pn.notify_aia_exchange(
        user_id=11,
        role="viewer",
        result={"used_aia": 25, "mccc": 0.12, "fuel": 0.03, "gas": 0.04},
    )
    assert len(captured_notifs) == 2
    assert captured_notifs[0]["notif_type"] == "ad_rated"
    assert captured_notifs[0]["user_id"] == 22
    assert captured_notifs[0]["message2"] == "Great beat!"
    assert captured_notifs[1]["notif_type"] == "aia_exchange"
    assert captured_notifs[1]["user_id"] == 11


def test_notify_live_watch_and_interactions(captured_notifs):
    viewer = SimpleNamespace(id=30, username="carol")
    live_session = SimpleNamespace(id=99, host_id=40, title="Midnight Jam")

    count = pn.notify_live_watch_play(
        viewer=viewer,
        live_session=live_session,
        viewer_rewards={"mccc": 0.4, "fuel": 0.1, "gas": 0.05},
        host_rewards={"mccc": 0.2, "fuel": 0.05, "gas": 0.02},
        seconds_watched=45,
    )
    assert count == 2
    assert pn.notify_live_interaction(
        sender=viewer,
        live_session=live_session,
        interaction_type="tip",
        multiplier=5,
        custom_message="Keep going!",
    )
    by_type = {item["notif_type"]: item for item in captured_notifs}
    assert by_type["live_watch"]["user_id"] == 40
    assert by_type["live_playtime_own"]["user_id"] == 30
    assert by_type["live_tip"]["user_id"] == 40
    assert by_type["live_tip"]["message2"] == "Keep going!"


def test_cooldown_prevents_duplicate_notifications(monkeypatch):
    monkeypatch.setattr(pn, "_recent_notif_exists", lambda *_a, **_k: True)
    called = []
    monkeypatch.setattr(pn, "stage_notification", lambda *_a, **_k: called.append(1))

    track = SimpleNamespace(id=1, title="Track")
    assert pn.notify_track_own_play(
        listener_id=1,
        track=track,
        listener_rewards={"mccc": 0.1, "fuel": 0, "gas": 0},
    ) is False
    assert called == []


def test_notification_direction_splits_input_and_output():
    assert notification_direction("playtime_own") == "output"
    assert notification_direction("ad_playtime_own") == "output"
    assert notification_direction("live_playtime_own") == "output"
    assert notification_direction("aia_exchange") == "output"
    assert notification_direction("playlist_stream_fee") == "output"

    assert notification_direction("playtime") == "input"
    assert notification_direction("ad_view") == "input"
    assert notification_direction("ad_rated") == "input"
    assert notification_direction("live_watch") == "input"
    assert notification_direction("live_tip") == "input"
    assert notification_direction("liked") == "input"

    assert notification_direction("claim_eligible") is None
    assert notification_direction("system_alert") is None
