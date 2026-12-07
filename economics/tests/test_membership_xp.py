import json
from datetime import datetime

import pytest
from flask_login import LoginManager

import blockchain_models as models
from extensions import db
from musicchain.models.test_pilot_store import TestPilotContribution as PilotContribution
from routes.i3ank.i3ank_routes import i3ank_bp
from routes.tier.tier_functions import get_tier_transition_snapshots


@pytest.fixture()
def membership_db(app):
    for model in (models.BlockModel, models.TransactionModel, models.TInteraction, PilotContribution):
        model.__table__.create(db.engine)


def test_membership_upgrade_requires_both_gates_and_resets_stage_xp(membership_db, monkeypatch):
    user = models.User(
        id=1, username="member", email="member@example.test", password_hash="test",
        badge="Silver", tier="Silver", tier_history={"legacy": {"Silver": "2025-01-01"}},
        mccc_balance=10, fuel_balance=6, gas_balance=6,
        mccc_delivered=10, fuel_delivered=6, gas_delivered=6,
    )
    db.session.add(user)
    stats = {"uploads": 18, "interactions": 1500, "playtime": 2073600}
    monkeypatch.setattr(models, "collect_membership_stats", lambda user_id: stats)
    monkeypatch.setattr("routes.helpers.creator_alerts.notify_followers_membership_upgraded", lambda *args, **kwargs: None)
    listening = models.TransactionModel(
        id=1, user_id=user.id, block=models.BlockModel(index=1, block_type="listenings"),
        tx_type="listen_summary", timestamp=datetime(2025, 1, 2),
        data=json.dumps({"delta_playtime": 5101 * 600}),
    )
    db.session.add(listening)
    db.session.commit()

    evaluation = models.evaluate_membership_upgrade(user)
    assert evaluation["normal_path_eligible"]
    assert evaluation["eligible_path"]["index"] == 1
    assert evaluation["eligible_path"]["fully_eligible"]
    assert not evaluation["eligible"]
    assert "5,931" in models.attempt_membership_upgrade(user)
    assert user.badge == "Silver"
    assert user.fuel_balance == 6

    db.session.add_all([
        PilotContribution(
            id=index, user_id=user.id, kind="blockchain", status="accepted",
            title="Report", description="Details", created_at=datetime(2025, 1, 2),
        )
        for index in range(1, 25)
    ])
    db.session.commit()

    stats["interactions"] = 1499
    evaluation = models.evaluate_membership_upgrade(user)
    assert evaluation["xp_requirement"]["total_xp"] == 5931
    assert evaluation["xp_requirement"]["test_pilot_xp"] == 830
    assert evaluation["xp_requirement"]["met"]
    assert not evaluation["eligible"]
    models.attempt_membership_upgrade(user)
    assert user.badge == "Silver"
    assert user.fuel_balance == 6

    stats["interactions"] = 1500
    assert models.evaluate_membership_upgrade(user)["eligible"]
    assert "successful" in models.attempt_membership_upgrade(user)
    assert user.badge == "Gold"
    assert user.fuel_balance == 3
    assert get_tier_transition_snapshots(user)[-1]["integrity_valid"]
    next_stage = models.evaluate_membership_upgrade(user)["xp_requirement"]
    assert next_stage["target_xp"] == 12879
    assert next_stage["total_xp"] == 0
    assert not next_stage["met"]


def test_iron_requires_listening_week_even_with_enough_xp(membership_db, monkeypatch):
    user = models.User(
        id=1, username="listener", email="listener@example.test", password_hash="test",
        badge="Iron", signed_up_at=datetime(2025, 1, 1),
    )
    db.session.add(user)
    db.session.add(models.TransactionModel(
        id=1, user_id=user.id, block=models.BlockModel(index=1, block_type="listenings"),
        tx_type="listen_summary", timestamp=datetime(2025, 1, 2),
        data=json.dumps({"delta_playtime": 531 * 600}),
    ))
    db.session.commit()
    monkeypatch.setattr(models, "collect_membership_stats", lambda user_id: {
        "uploads": 5, "interactions": 103, "playtime": 259200,
    })

    evaluation = models.evaluate_membership_upgrade(user)
    assert evaluation["normal_path_eligible"]
    assert evaluation["xp_requirement"]["total_xp"] == 531
    assert not evaluation["xp_requirement"]["listening_week_qualified"]
    assert not evaluation["eligible"]


def test_library_xp_groups_saved_field_states_without_changing_stage_xp():
    from musicchain.economics.membership_xp import replay_membership_xp

    timestamp = datetime(2025, 1, 2)
    labels = ("saturated", "resonating", "emerging", "dormant", "frozen")
    listens = [
        (index, timestamp, {
            "delta_playtime": 600,
            "membership_economics_snapshot": {
                "thermodynamic_field_projection": {
                    "state_after_event": {"heat_state": label},
                },
            },
        })
        for index, label in enumerate(labels)
    ]
    listens.append((len(labels), timestamp, {"delta_playtime": 600}))
    result = replay_membership_xp(
        listens + [listens[0]],
        [("like", 1, {"economic_snapshot": {"calculation_version": "v1"}})],
        current_tier="Silver", target=5931,
    )

    assert result["activity_xp"] == 6.25
    assert result["xp_by_thermal_state"] == {
        "hot": 1.0, "neutral": 1.0, "emerging": 1.0,
        "cold": 1.0, "frozen": 1.0, "unclassified": 1.25,
    }


@pytest.mark.parametrize("path_available", [True, False])
def test_membership_api_previews_saved_tier_without_certifying_upgrade(app, membership_db, monkeypatch, path_available):
    if not path_available:
        def fail_path_evaluation(user):
            raise RuntimeError("Normal path counters unavailable")

        monkeypatch.setattr(models, "evaluate_normal_membership_upgrade", fail_path_evaluation)

    user = models.User(
        id=1, username="member", email="member@example.test", password_hash="test",
        badge="Bronze", signed_up_at=datetime(2025, 1, 1),
    )
    db.session.add(user)
    for index, tier in enumerate(("Iron", "Bronze", None), start=1):
        snapshot = {"membership_at_event": {"listener": tier}}
        db.session.add(models.TransactionModel(
            id=index, user_id=user.id, block=models.BlockModel(index=index, block_type="listenings"),
            tx_type="listen_summary", timestamp=datetime(2025, 1, 2),
            data=json.dumps({"delta_playtime": 1713 * 600, "membership_economics_snapshot": snapshot}),
        ))
    db.session.add(models.TInteraction(
        id=1, user_id=user.id, interaction_type="boost", timestamp=datetime(2025, 1, 2),
        data={
            "economic_snapshot": True,
            "membership_at_event": {"listener": "Bronze"},
            "thermodynamic_field_projection": {
                "state_before_event": {"heat_state": "hot"},
            },
        },
    ))
    db.session.commit()

    LoginManager(app).user_loader(lambda user_id: db.session.get(models.User, int(user_id)))
    app.register_blueprint(i3ank_bp)
    client = app.test_client()
    with client.session_transaction() as login_session:
        login_session["_user_id"] = str(user.id)
    response = client.get("/api/ithree/membership-xp")

    assert response.status_code == 200
    data = response.get_json()
    assert data["available"]
    assert data["activity_preview"]["status"] == "saved_tier_only"
    assert data["activity_preview"]["listening_commits"] == 1
    assert data["activity_preview"]["interaction_xp"] == 0.5
    assert data["activity_preview"]["xp_by_thermal_state"]["hot"] == 0.5
    assert data["test_pilot_bonus"]["preview_status"] == "missing_tier_start"
    assert data["upgrade_check"]["xp_requirement"]["total_xp"] == 1713.5
    assert not data["upgrade_check"]["xp_requirement"]["met"]
    assert not data["upgrade_check"]["eligible"]


def test_resolve_tier_and_interaction_snapshot_respect_badge_when_tier_is_default(membership_db):
    from datetime import timezone
    from musicchain.economics.ithree_engine import build_membership_progress_preview
    from routes.interactions.track_interactions import _interaction_economics_snapshot
    from routes.tier.tier_functions import resolve_tier

    now = datetime.now(timezone.utc)
    listener = models.User(
        id=10, username="bronze_listener", email="bronze@example.test", password_hash="test",
        badge="Bronze", signed_up_at=datetime(2025, 1, 1),
    )
    creator = models.User(
        id=11, username="silver_creator", email="silver@example.test", password_hash="test",
        badge="Silver", signed_up_at=datetime(2025, 1, 1),
    )
    db.session.add_all([listener, creator])
    db.session.flush()

    assert resolve_tier(listener, now) == "Bronze"
    assert resolve_tier(creator, now) == "Silver"

    rewards = {
        role: {"mccc": 0.1, "fuel": 0.2, "gas": 0.3}
        for role in ("listener", "creator", "chain")
    }
    for track_id in range(1, 7):
        db.session.add(models.TInteraction(
            id=track_id,
            user_id=listener.id,
            track_id=track_id,
            track_owner_id=creator.id,
            interaction_type="like",
            timestamp=now,
            data=_interaction_economics_snapshot("Like", now, listener, creator, rewards),
        ))
    db.session.commit()

    progress = build_membership_progress_preview(db.session, listener, now)
    assert progress["activity_preview"]["status"] == "saved_tier_only"
    assert progress["activity_preview"]["interaction_xp"] == 1.5
    assert progress["activity_preview"]["activity_xp"] == 1.5
