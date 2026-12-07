"""Regression tests for new-user welcome present freebies (130 PIA/TIA, 3.1333 McCC, 15 Fuel, 31 Gas)."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
from flask import Flask
from flask_login import LoginManager

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import blockchain_models as bm  # noqa: E402
from extensions import db  # noqa: E402
from musicchain.continuity.freebie_policy import NEW_ERA_FREEBIE  # noqa: E402
from musicchain.users.economic_node import (  # noqa: E402
    has_claimed_freebies,
    needs_freebie_tutorial,
)
from routes.cash.claim_3day_generation import cash_claim_bp  # noqa: E402


@pytest.fixture()
def freebie_app():
    app = Flask(
        __name__,
        template_folder=str(PROJECT_ROOT / "templates"),
        static_folder=str(PROJECT_ROOT / "static"),
    )
    app.config.update(
        SQLALCHEMY_DATABASE_URI="sqlite:///:memory:",
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
        SECRET_KEY="unit-test-welcome-freebies",
        TESTING=True,
        WTF_CSRF_ENABLED=False,
    )
    db.init_app(app)
    login_manager = LoginManager(app)

    @login_manager.user_loader
    def _load(uid):
        return db.session.get(bm.User, int(uid))

    app.register_blueprint(cash_claim_bp)

    tables = [
        bm.User.__table__,
        bm.ActionBlock.__table__,
    ]
    with app.app_context():
        db.metadata.create_all(bind=db.engine, tables=tables)
        yield app
        db.session.remove()
        db.metadata.drop_all(bind=db.engine, tables=tables)


def test_new_user_defaults_match_welcome_present_and_transfer_freebies(freebie_app):
    with freebie_app.app_context():
        user = bm.User(
            id=901,
            username="new_welcome_user",
            email="welcome@example.test",
            is_verified=True,
        )
        user.set_password("StrongPass123!")
        db.session.add(user)
        db.session.commit()

        assert user.free_pinteractions == int(NEW_ERA_FREEBIE["pinteractions"]) == 130
        assert user.free_tinteractions == int(NEW_ERA_FREEBIE["tinteractions"]) == 130
        assert user.free_mccc == pytest.approx(float(NEW_ERA_FREEBIE["mccc"]))
        assert user.free_mccc == pytest.approx(3.1333)
        assert user.free_fuel == pytest.approx(float(NEW_ERA_FREEBIE["fuel"]))
        assert user.free_fuel == pytest.approx(15.0)
        assert user.free_gas == pytest.approx(float(NEW_ERA_FREEBIE["gas"]))
        assert user.free_gas == pytest.approx(31.0)

        assert needs_freebie_tutorial(user) is True
        assert has_claimed_freebies(user) is False

        transferred = user.transfer_freebies()
        assert transferred is True

        assert user.pinteraction_balance == 130
        assert user.tinteraction_balance == 130
        assert user.mccc_balance == pytest.approx(3.1333)
        assert user.fuel_balance == pytest.approx(15.0)
        assert user.gas_balance == pytest.approx(31.0)

        assert user.free_pinteractions == 0
        assert user.free_tinteractions == 0
        assert user.free_mccc == pytest.approx(0.0)
        assert user.free_fuel == pytest.approx(0.0)
        assert user.free_gas == pytest.approx(0.0)
        assert user.freebie_claimed_at is not None

        assert needs_freebie_tutorial(user) is False
        assert has_claimed_freebies(user) is True

        # Idempotent: calling again does not double-credit
        assert user.transfer_freebies() is False
        assert user.mccc_balance == pytest.approx(3.1333)
        assert user.fuel_balance == pytest.approx(15.0)
        assert user.gas_balance == pytest.approx(31.0)


def test_transfer_freebies_api_transfers_full_welcome_present_and_legacy_values(freebie_app):
    with freebie_app.app_context():
        user = bm.User(
            id=902,
            username="api_welcome_user",
            email="apiwelcome@example.test",
            is_verified=True,
        )
        user.set_password("StrongPass123!")
        db.session.add(user)
        db.session.commit()
        uid = user.id

        legacy_user = bm.User(
            id=903,
            username="legacy_welcome_user",
            email="legacy@example.test",
            is_verified=True,
            free_mccc=1.03,
            free_fuel=13.0,
            free_gas=13.0,
            free_pinteractions=130,
            free_tinteractions=130,
        )
        legacy_user.set_password("StrongPass123!")
        db.session.add(legacy_user)
        db.session.commit()

        assert legacy_user.transfer_freebies() is True
        assert legacy_user.mccc_balance == pytest.approx(1.03)
        assert legacy_user.fuel_balance == pytest.approx(13.0)
        assert legacy_user.gas_balance == pytest.approx(13.0)
        assert legacy_user.pinteraction_balance == 130
        assert legacy_user.tinteraction_balance == 130

    client = freebie_app.test_client()
    with client.session_transaction() as sess:
        sess["_user_id"] = str(uid)
        sess["_fresh"] = True

    resp = client.post("/api/transfer-freebies")
    assert resp.status_code == 200
    payload = resp.get_json()
    assert payload["success"] is True
    assert payload["freebies_available"] is False
    assert payload["balances"]["mccc"] == pytest.approx(3.1333)
    assert payload["balances"]["fuel"] == pytest.approx(15.0)
    assert payload["balances"]["gas"] == pytest.approx(31.0)
    assert payload["balances"]["pinteraction"] == 130.0
    assert payload["balances"]["tinteraction"] == 130.0
