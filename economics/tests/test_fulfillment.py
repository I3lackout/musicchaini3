from __future__ import annotations

import pytest

from blockchain_models import Track, User
from routes.track.track_routes import Playlist
from economics import service
from economics.catalog import seed_catalog
from economics.entitlements import (
    active_playlist_credit_count,
    active_upload_credit_count,
    consume_playlist_credit_if_needed,
    consume_upload_credit_if_needed,
    grant_playlist_credit,
    grant_upload_credit,
    release_playlist_credit_if_consumed,
)
from economics.models import EconomicsLedgerEntry


def _make_user(session, *, badge="Iron", username="tester", user_id=1001):
    user = User(
        id=user_id,
        username=username,
        email=f"{username}@example.test",
        password_hash="not-used",
        badge=badge,
    )
    session.add(user)
    session.commit()
    return user


def _make_track(session, user, index):
    track = Track(
        id=2000 + index,
        user_id=user.id,
        artistname=user.username,
        trackname=f"Track {index}",
        title=f"Track {index}",
        audio_filename=f"track-{index}.mp3",
        track_image_filename=f"track-{index}.jpg",
    )
    session.add(track)
    session.commit()
    return track


@pytest.fixture()
def seeded(session):
    seed_catalog(session)
    return session


def test_resource_order_credits_existing_user_balances_once(seeded):
    user = _make_user(seeded)
    order = service.create_order(user, "mccc-1", session=seeded)

    service.confirm_payment(
        order,
        amount_minor=order.amount_minor,
        currency="EUR",
        provider_event_id="evt-resource",
        session=seeded,
    )
    seeded.refresh(user)

    assert user.mccc_balance == pytest.approx(1.0)
    assert user.tinteraction_balance == 5
    assert user.pinteraction_balance == 4

    ledger = seeded.query(EconomicsLedgerEntry).filter_by(order_id=order.id).all()
    assert {entry.resource for entry in ledger} == {"mccc", "tinteractions", "pinteractions"}

    # A repeated fulfillment must not credit again.
    service.fulfill_order(order, session=seeded)
    seeded.refresh(user)
    assert user.mccc_balance == pytest.approx(1.0)
    assert user.tinteraction_balance == 5


def test_upload_credit_is_kept_until_base_allowance_is_exceeded(seeded):
    user = _make_user(seeded, badge="Iron")
    grant_upload_credit(user.id, session=seeded)

    for index in range(5):
        _make_track(seeded, user, index)

    assert active_upload_credit_count(user.id, seeded) == 1
    assert consume_upload_credit_if_needed(user, session=seeded) is None
    assert active_upload_credit_count(user.id, seeded) == 1

    sixth = _make_track(seeded, user, 6)
    consumed = consume_upload_credit_if_needed(
        user, track_id=sixth.id, session=seeded
    )

    assert consumed is not None
    assert consumed.consumed_track_id == sixth.id
    assert active_upload_credit_count(user.id, seeded) == 0


def test_upload_credit_consumption_can_repeat_for_multiple_credits(seeded):
    user = _make_user(seeded, badge="Iron")
    grant_upload_credit(user.id, session=seeded)
    grant_upload_credit(user.id, session=seeded)

    for index in range(7):
        _make_track(seeded, user, index)

    first = consume_upload_credit_if_needed(user, session=seeded)
    second = consume_upload_credit_if_needed(user, session=seeded)
    third = consume_upload_credit_if_needed(user, session=seeded)

    assert first is not None
    assert second is not None
    assert third is None
    assert active_upload_credit_count(user.id, seeded) == 0


def _make_playlist(session, user, index):
    playlist = Playlist(
        id=3000 + index,
        user_id=user.id,
        name=f"Playlist {index}",
        description=f"Curated mix {index}",
    )
    session.add(playlist)
    session.commit()
    return playlist


def test_playlist_pass_fulfillment_and_consumption(seeded):
    user = _make_user(seeded, badge="Iron", username="curator", user_id=1002)
    # Iron base limit is 2 playlists
    _make_playlist(seeded, user, 1)
    _make_playlist(seeded, user, 2)

    assert active_playlist_credit_count(user.id, seeded) == 0
    # User buys +1 playlist pass
    grant_playlist_credit(user.id, session=seeded)
    assert active_playlist_credit_count(user.id, seeded) == 1

    # Creating 3rd playlist consumes the extra slot
    third = _make_playlist(seeded, user, 3)
    consumed = consume_playlist_credit_if_needed(user, playlist_id=third.id, session=seeded)

    assert consumed is not None
    assert consumed.consumed_playlist_id == third.id
    assert active_playlist_credit_count(user.id, seeded) == 0

    # Deleting the 3rd playlist releases the credit back to active
    released = release_playlist_credit_if_consumed(third.id, session=seeded)
    assert released is not None
    assert released.id == consumed.id
    assert active_playlist_credit_count(user.id, seeded) == 1


def test_pay_playlist_pass_with_mccc_0_2967(seeded):
    user = _make_user(seeded, badge="Iron", username="slotbuyer", user_id=1003)
    user.mccc_balance = 1.0000
    seeded.commit()

    result = service.pay_order_with_resource(user, "playlist-pass-1", "mccc", quantity=1, session=seeded)

    assert result["success"] is True
    assert result["spent"]["resource"] == "mccc"
    assert result["spent"]["amount"] == pytest.approx(0.2967)
    assert user.mccc_balance == pytest.approx(1.0 - 0.2967)
    assert active_playlist_credit_count(user.id, seeded) == 1
