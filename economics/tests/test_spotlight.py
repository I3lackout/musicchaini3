from __future__ import annotations

from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from blockchain_models import Track, User
from economics import service
from economics.catalog import seed_catalog
from economics.models import TrackSpotlight
from economics.service import EconomicsError
from economics.spotlight import (
    activate_paid_spotlight,
    consider_auto_spotlight,
    list_public_spotlights,
    next_queued_spotlight,
    score_track,
)


def _user(session, balance=5.0):
    user = User(
        id=8801,
        username="spotlight",
        email="spotlight@example.test",
        password_hash="not-used",
        badge="Iron",
        mccc_balance=balance,
    )
    session.add(user)
    session.commit()
    return user


def _track(session, user, **overrides):
    fields = dict(
        id=8802,
        user_id=user.id,
        artistname=user.username,
        trackname="Floor",
        title="Floor",
        audio_filename="floor.mp3",
        track_image_filename="floor.jpg",
        bpm=128,
        energy=76,
        mood_tag="Drive / Peak Time",
    )
    fields.update(overrides)
    track = Track(**fields)
    session.add(track)
    session.commit()
    return track


@pytest.fixture()
def seeded(session):
    seed_catalog(session)
    return session


def test_dancefloor_reading_clears_the_spotlight_floor():
    reading = score_track(SimpleNamespace(bpm=128, energy=76, mood_tag="Drive / Peak Time"))
    assert reading["eligible"] is True
    assert reading["score"] >= 72


def test_missing_audio_reading_is_not_spotlighted():
    reading = score_track(SimpleNamespace(bpm=None, energy=None, mood_tag=None))
    assert reading["eligible"] is False
    assert reading["score"] == 0


def test_upload_reading_places_an_algorithm_spot(seeded):
    user = _user(seeded)
    track = _track(seeded, user)
    placed = consider_auto_spotlight(track, session=seeded)
    assert placed["placed"] is True
    cards = list_public_spotlights(session=seeded)
    assert cards[0]["id"] == track.id
    assert cards[0]["source"] == "auto"


def test_paid_spotlight_leads_and_requires_a_track(seeded):
    user = _user(seeded)
    track = _track(seeded, user, bpm=90, energy=20, mood_tag="Chill / Deep")
    with pytest.raises(EconomicsError) as exc:
        service.pay_order_with_resource(user, "track-spotlight", "mccc", session=seeded)
    assert exc.value.code == "spotlight_track_required"
    seeded.refresh(user)
    assert user.mccc_balance == 5.0

    result = service.pay_order_with_resource(
        user, "track-spotlight", "mccc", track_id=track.id, session=seeded
    )
    assert result["fulfillment"]["details"]["spotlight"]["track_id"] == track.id
    row = seeded.query(TrackSpotlight).filter_by(source="paid", track_id=track.id).one()
    assert row.order_id is not None
    cards = list_public_spotlights(session=seeded)
    assert cards[0]["source"] == "paid"
    assert cards[0]["id"] == track.id


def _now():
    return datetime.now(timezone.utc)


def _spot_row(session, track, user, source="auto", *, start=None, end=None):
    now = _now()
    row = TrackSpotlight(
        track_id=track.id,
        user_id=user.id,
        source=source,
        score=88.0,
        reason="Paid spotlight · 7 days" if source == "paid" else "128 BPM, 76% energy",
        starts_at=start or now - timedelta(hours=1),
        ends_at=end or now + timedelta(days=3),
    )
    session.add(row)
    session.commit()
    return row


def _buy_spotlight(session, user, track, *, days=7):
    order = SimpleNamespace(
        id=59001,
        user_id=user.id,
        quantity=1,
        pricing_snapshot={"track_id": track.id},
    )
    product = SimpleNamespace(fulfillment_json={"spotlight_credits": 1, "duration_days": days})
    return activate_paid_spotlight(order, product, session)


def test_auto_fill_needs_a_free_slot(seeded):
    user = _user(seeded)
    first = _track(seeded, user, id=8803)
    second = _track(seeded, user, id=8804)
    third = _track(seeded, user, id=8805)
    _spot_row(seeded, first, user)
    _spot_row(seeded, second, user)
    placed = consider_auto_spotlight(third, session=seeded)
    assert placed["placed"] is False
    assert "slots" in placed["reason"].lower()


def test_paid_pick_queues_behind_two_paid_slots(seeded):
    user = _user(seeded)
    buyer = _track(seeded, user, id=8806)
    early = _track(seeded, user, id=8807)
    late = _track(seeded, user, id=8808)
    early_end = _now() + timedelta(days=2)
    late_end = _now() + timedelta(days=5)
    _spot_row(seeded, early, user, "paid", end=early_end)
    _spot_row(seeded, late, user, "paid", end=late_end)

    result = _buy_spotlight(seeded, user, buyer)
    assert result["queued"] is True
    assert result["starts_at"] is not None
    starts = datetime.fromisoformat(result["starts_at"])
    assert abs((starts - early_end).total_seconds()) < 5

    cards = list_public_spotlights(session=seeded)
    assert [c["source"] for c in cards] == ["paid", "paid"]
    assert buyer.id not in [c["id"] for c in cards]

    up_next = next_queued_spotlight(session=seeded)
    assert up_next is not None and up_next["id"] == buyer.id


def test_paid_pick_takes_a_slot_from_auto_fillers(seeded):
    user = _user(seeded)
    buyer = _track(seeded, user, id=8809)
    filler = _track(seeded, user, id=8810)
    holder = _track(seeded, user, id=8811)
    _spot_row(seeded, filler, user, "auto", end=_now() + timedelta(days=3))
    holder_row = _spot_row(seeded, holder, user, "auto", end=_now() + timedelta(days=4))

    result = _buy_spotlight(seeded, user, buyer)
    assert result["queued"] is False
    seeded.refresh(holder_row)
    assert holder_row.ends_at.replace(tzinfo=timezone.utc) <= _now()

    cards = list_public_spotlights(session=seeded)
    sources = {c["id"]: c["source"] for c in cards}
    assert sources.get(buyer.id) == "paid"
    assert sources.get(filler.id) == "auto"


def test_paid_pick_supersedes_own_auto_spot(seeded):
    user = _user(seeded)
    buyer = _track(seeded, user, id=8812)
    other = _track(seeded, user, id=8813)
    _spot_row(seeded, other, user, "auto")
    auto_row = _spot_row(seeded, buyer, user, "auto")

    result = _buy_spotlight(seeded, user, buyer)
    assert result["queued"] is False
    seeded.refresh(auto_row)
    assert auto_row.ends_at.replace(tzinfo=timezone.utc) <= _now()

    cards = list_public_spotlights(session=seeded)
    assert len(cards) == 2
    assert cards[0]["id"] == buyer.id and cards[0]["source"] == "paid"
