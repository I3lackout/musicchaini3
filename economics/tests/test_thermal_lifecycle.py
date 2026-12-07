from datetime import date, timedelta

import pytest

from routes.helpers.thermal_lifecycle import calculate_thermal_status


TODAY = date(2026, 11, 12)


@pytest.mark.parametrize(
    "current, previous, level",
    [(20, 0, 3), (10, 3, 2), (4, 3, 1), (4, 4, 0), (2, 4, -1), (0, 5, -2)],
)
def test_thermal_levels(current, previous, level):
    yesterday = TODAY - timedelta(days=1)
    previous_window = TODAY - timedelta(days=7)
    events = (
        [(TODAY, user) for user in range(current)]
        + [(yesterday, user) for user in range(current)] * 2
        + [(previous_window, user) for user in range(previous)]
        + [(TODAY + timedelta(days=1), 1000)]
    )

    status = calculate_thermal_status(TODAY - timedelta(days=14), TODAY, events, [])

    assert (status.level, status.pressure, status.previous_pressure, status.velocity) == (
        level, current, previous, current - previous,
    )


def test_frost_boundary_and_community_reactivation():
    uploaded = TODAY - timedelta(days=103)
    assert calculate_thermal_status(uploaded, TODAY - timedelta(days=1), [], []).level == 0
    assert calculate_thermal_status(uploaded, TODAY, [], []).level == -3

    listens = [(TODAY, user) for user in (1, 2, 3)]
    feedback = [(TODAY, user) for user in (1, 1, 4)]
    assert calculate_thermal_status(uploaded, TODAY, listens, feedback).level == -3

    feedback.append((TODAY, 2))
    status = calculate_thermal_status(uploaded, TODAY, listens, feedback)
    assert (status.level, status.pressure) == (1, 5)
    assert calculate_thermal_status(uploaded, TODAY + timedelta(days=15), listens, feedback).level == 0
    assert calculate_thermal_status(uploaded, TODAY + timedelta(days=103), listens, feedback).level == -3


def test_feedback_cannot_be_carried_over_into_frost():
    uploaded = TODAY - timedelta(days=104)
    frost_day = TODAY - timedelta(days=1)
    feedback = [(frost_day - timedelta(days=1), user) for user in (1, 2)]
    listens = [(TODAY, user) for user in (1, 2, 3)]

    assert calculate_thermal_status(uploaded, TODAY, listens, feedback).level == -3


@pytest.mark.parametrize("interaction", ["like", "boost", "track-follow", "follow", "download", "comment"])
def test_track_status_reads_qualified_ledger_events(app, session, monkeypatch, interaction):
    import json
    from datetime import datetime
    from types import SimpleNamespace

    from sqlalchemy import text

    from routes.helpers import track_thermal_status as ledger

    now = datetime(2026, 11, 12, 12)
    monkeypatch.setattr(ledger, "utc_now_naive", lambda: now)

    # Minimal SQLite tables containing the columns used by the ledger queries.
    for name in ("transactions", "blocks", "user"):
        session.execute(text(f"DROP TABLE IF EXISTS {name}"))
    session.execute(text("CREATE TABLE user (id INTEGER, email_verified BOOLEAN, is_deleted BOOLEAN)"))
    session.execute(text(
        "CREATE TABLE blocks (track_id INTEGER, user_id INTEGER, timestamp DATETIME, "
        "block_type TEXT, is_mined BOOLEAN, is_phantom BOOLEAN, committed_playtime FLOAT)"
    ))
    session.execute(text(
        "CREATE TABLE transactions (track_id INTEGER, user_id INTEGER, timestamp DATETIME, "
        "tx_type TEXT, data TEXT)"
    ))
    session.execute(text("INSERT INTO user VALUES (1,1,0), (2,1,0), (3,0,0), (4,1,0), (5,1,0)"))
    session.execute(text(
        "INSERT INTO blocks VALUES (42,1,:ts,'listenings',1,0,31), "
        "(42,2,:ts,'listenings',1,0,31), (42,2,:ts,'listenings',1,0,40), "
        "(42,3,:ts,'listenings',1,0,31), (42,4,:ts,'listenings',1,0,30), "
        "(42,5,:ts,'listenings',1,1,31), (43,4,:ts,'listenings',1,0,31)"
    ), {"ts": now})
    session.execute(text(
        "INSERT INTO transactions VALUES (42,2,:ts,:type,:data), "
        "(42,2,:ts,:type,:data), (42,4,:ts,:type,:data)"
    ), {"ts": now, "type": f"tinteraction_{interaction}",
        "data": json.dumps({"comment_text": "The bass drops at 0:42."})})

    track = SimpleNamespace(id=42, user_id=1, uploaded_at=now - timedelta(days=10))
    status = ledger.track_thermal_status(track)
    assert (status.level, status.pressure, status.previous_pressure, status.velocity) == (1, 2, 0, 2)


def test_thermal_history_replays_frost_and_reactivation_by_day():
    first = TODAY - timedelta(days=2)
    uploaded = first - timedelta(days=102)
    listens = [(TODAY, user) for user in (1, 2, 3)]
    feedback = [(TODAY, user) for user in (1, 2)]

    status = calculate_thermal_status(uploaded, TODAY, listens, feedback, history_days=3)

    assert [day for day, _ in status.history] == [first, TODAY - timedelta(days=1), TODAY]
    assert [reading.level for _, reading in status.history] == [0, -3, 1]
    assert [reading.pressure for _, reading in status.history] == [0, 0, 5]
    assert [reading.velocity for _, reading in status.history] == [0, 0, 5]
    assert status.history[-1][1].badge == status.badge


def test_thermal_history_starts_at_upload_and_tracks_window_rollover():
    uploaded = TODAY - timedelta(days=7)
    listens = [(uploaded, 1)]

    status = calculate_thermal_status(uploaded, TODAY, listens, [], history_days=14)

    assert len(status.history) == 8
    assert status.history[0][0] == uploaded
    assert status.history[-2][1].pressure == 1
    assert (status.pressure, status.previous_pressure, status.velocity) == (0, 1, -1)
