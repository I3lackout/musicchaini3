"""Isolated SQLite tests for scripts/swap_user_ids_103_215.py."""

from __future__ import annotations

import sys
from datetime import datetime, timezone
from pathlib import Path

from flask import Flask
import pytest
from sqlalchemy import event

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import blockchain_models as bm
from economics.catalog import seed_catalog
from economics.models import (
    ECONOMICS_TABLES,
    EconomicsLedgerEntry,
    EconomicsOrder,
    EconomicsProduct,
    EntitlementStatus,
    OrderStatus,
    PlaylistEntitlement,
)
from extensions import db
from musicchain.models.triad_soul_store import ListenTriadEventRow
from scripts.swap_user_ids_103_215 import discover_user_id_targets, swap_user_ids


def _create_isolated_app(db_path: Path) -> Flask:
    app = Flask(__name__)
    app.config["SQLALCHEMY_DATABASE_URI"] = f"sqlite:///{db_path}"
    app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
    app.config["TESTING"] = True
    app.config["SECRET_KEY"] = "swap-test-secret"
    db.init_app(app)

    tables = [
        bm.User.__table__,
        bm.UserI3Profile.__table__,
        bm.UserI3Block.__table__,
        bm.BlockModel.__table__,
        bm.ActionBlock.__table__,
        ListenTriadEventRow.__table__,
        *ECONOMICS_TABLES,
    ]
    with app.app_context():
        for tbl in tables:
            for col in tbl.primary_key.columns:
                if isinstance(col.type, db.BigInteger) and len(tbl.primary_key.columns) == 1:
                    col.type = db.Integer()
        db.metadata.create_all(bind=db.engine, tables=tables)

        @event.listens_for(db.engine, "connect")
        def _enable_sqlite_fks(dbapi_conn, _record):
            cur = dbapi_conn.cursor()
            cur.execute("PRAGMA foreign_keys=ON")
            cur.close()

    return app


def _seed_swap_fixture(session) -> None:
    seed_catalog(session, update_existing=True)

    session.add_all(
        [
            bm.User(
                id=31,
                username="I3LACKOUT",
                email="i3lackout@example.test",
                password_hash="hash-31",
                is_admin=True,
                is_verified=True,
                email_verified=True,
            ),
            bm.User(
                id=103,
                username="!iThreei3!",
                email="ithreei3@system.local",
                password_hash="hash-103",
                is_admin=True,
                is_verified=True,
                email_verified=False,
                mccc_balance=0.0,
                fuel_balance=0.0,
            ),
            bm.User(
                id=215,
                username="I3oOoMeR",
                email="i3ooomer@example.test",
                password_hash="hash-215",
                is_admin=False,
                is_verified=True,
                email_verified=True,
                mccc_balance=42.5,
                fuel_balance=7.25,
            ),
        ]
    )
    session.flush()

    session.add_all(
        [
            bm.UserI3Profile(
                user_id=103,
                primary_role="Admin",
                i3_code=103,
                state="verified",
                trust_score=10.0,
                permissions={
                    "can_stream": True,
                    "can_upload": True,
                    "can_trade": True,
                    "can_moderate": True,
                    "can_admin": True,
                    "can_manage_users": True,
                },
            ),
            bm.UserI3Profile(
                user_id=215,
                primary_role="Fan",
                i3_code=215,
                state="active",
                trust_score=1.0,
                permissions={
                    "can_stream": True,
                    "can_upload": True,
                    "can_trade": True,
                    "can_moderate": False,
                    "can_admin": False,
                    "can_manage_users": False,
                },
            ),
        ]
    )
    session.add_all(
        [
            bm.UserI3Block(
                id=1,
                user_id=103,
                event_type="role_change",
                reason="Initial system admin",
                previous_hash="0" * 64,
                hash="a" * 64,
            ),
            bm.UserI3Block(
                id=2,
                user_id=215,
                event_type="trust_update",
                reason="Initial member block",
                previous_hash="0" * 64,
                hash="b" * 64,
            ),
        ]
    )
    session.add(
        bm.BlockModel(
            id=1,
            index=1,
            block_type="listenings",
            previous_hash="0" * 64,
            proof="100",
            nonce=1,
            hash="c" * 64,
            user_id=215,
            creator_id=31,
            committed_playtime=30.0,
            is_mined=True,
        )
    )
    # Two multi-column rows exercising (103, 215) + (215, 215) simultaneous column swap
    session.add(
        bm.ActionBlock(
            action_type="TRANSFER",
            actor_user_id=103,
            target_user_id=215,
            block_hash="ab1" + "0" * 61,
            confirmation_hash="cf1" + "0" * 61,
        )
    )
    session.flush()
    session.add(
        bm.ActionBlock(
            action_type="SELF_CHECK",
            actor_user_id=215,
            target_user_id=215,
            block_hash="ab2" + "0" * 61,
            confirmation_hash="cf2" + "0" * 61,
        )
    )
    session.flush()
    session.add(
        ListenTriadEventRow(
            event_id="triad-swap-evt-1",
            track_id=1,
            listener_id=215,
            creator_id=31,
            seconds=45.0,
            payload={"creator_mccc": 0.1, "listener_mccc": 0.05},
            genealogy={},
        )
    )

    prod = session.query(EconomicsProduct).filter_by(sku="upload-pass-1").first()
    order = EconomicsOrder(
        id=1,
        reference="I3-ORD-SWAP-215",
        user_id=215,
        product_id=prod.id,
        quantity=1,
        currency="EUR",
        unit_price_minor=499,
        base_amount_minor=499,
        amount_minor=499,
        status=OrderStatus.PAID,
        paid_at=datetime.now(timezone.utc),
    )
    session.add(order)
    session.flush()
    session.add(
        PlaylistEntitlement(
            id=1,
            user_id=215,
            order_id=order.id,
            quantity=1,
            status=EntitlementStatus.ACTIVE,
            source="purchase",
        )
    )
    session.add(
        EconomicsLedgerEntry(
            id=1,
            user_id=215,
            order_id=order.id,
            resource="mccc",
            delta=25.0,
            note="Paid order credit for I3oOoMeR",
        )
    )
    session.commit()


def test_swap_dry_run_is_read_only_and_reports_fk_and_non_fk_counts(tmp_path: Path):
    app = _create_isolated_app(tmp_path / "swap_dry_run.sqlite")
    with app.app_context():
        _seed_swap_fixture(db.session)
        targets = discover_user_id_targets(db.engine)
        assert "user_i3_profile" in targets
        assert "actionblock" in targets
        assert "actor_user_id" in targets["actionblock"]
        assert "target_user_id" in targets["actionblock"]
        assert "economics_order" in targets

        plan = swap_user_ids(db.session, execute=False)
        assert plan["status"] == "dry_run"
        assert plan["before"]["103"] == {"username": "!iThreei3!", "is_admin": True}
        assert plan["before"]["215"] == {"username": "I3oOoMeR", "is_admin": False}
        assert plan["affected_rows"]["economics_order"]["user_id"] == {"103": 0, "215": 1}
        assert plan["affected_rows"]["actionblock"]["actor_user_id"] == {"103": 1, "215": 1}
        assert plan["affected_rows"]["listen_triad_events"]["listener_id"] == {"103": 0, "215": 1}

        # Verify database state was not modified by dry-run
        assert db.session.get(bm.User, 103).username == "!iThreei3!"
        assert db.session.get(bm.User, 215).username == "I3oOoMeR"

        db.session.remove()
        db.engine.dispose()


def test_swap_execute_swaps_ids_balances_orders_i3_profiles_and_is_idempotent(tmp_path: Path):
    app = _create_isolated_app(tmp_path / "swap_execute.sqlite")
    with app.app_context():
        _seed_swap_fixture(db.session)

        result = swap_user_ids(db.session, execute=True)
        assert result["status"] == "executed"
        assert result["after"]["103"] == {"username": "I3oOoMeR", "is_admin": True}
        assert result["after"]["215"] == {"username": "!iThreei3!", "is_admin": False}

        u103 = db.session.get(bm.User, 103)
        u215 = db.session.get(bm.User, 215)
        assert u103.username == "I3oOoMeR"
        assert u103.is_admin is True
        assert u103.mccc_balance == pytest.approx(42.5)
        assert u103.fuel_balance == pytest.approx(7.25)

        assert u215.username == "!iThreei3!"
        assert u215.is_admin is False
        assert u215.mccc_balance == pytest.approx(0.0)
        assert u215.fuel_balance == pytest.approx(0.0)

        # FK and non-FK tables swapped consistently
        order = db.session.query(EconomicsOrder).filter_by(reference="I3-ORD-SWAP-215").one()
        assert order.user_id == 103
        assert db.session.get(PlaylistEntitlement, 1).user_id == 103
        assert db.session.get(EconomicsLedgerEntry, 1).user_id == 103
        assert db.session.get(bm.BlockModel, 1).user_id == 103
        assert db.session.get(bm.BlockModel, 1).creator_id == 31
        assert db.session.get(ListenTriadEventRow, "triad-swap-evt-1").listener_id == 103

        # Multi-column bijective swap check
        ab1 = db.session.get(bm.ActionBlock, 1)
        ab2 = db.session.get(bm.ActionBlock, 2)
        assert (ab1.actor_user_id, ab1.target_user_id) == (215, 103)
        assert (ab2.actor_user_id, ab2.target_user_id) == (103, 103)

        # UserI3Block & UserI3Profile role/code updates
        assert db.session.get(bm.UserI3Block, 1).user_id == 215
        assert db.session.get(bm.UserI3Block, 2).user_id == 103

        prof_103 = db.session.get(bm.UserI3Profile, 103)
        prof_215 = db.session.get(bm.UserI3Profile, 215)
        assert prof_103.primary_role == "Admin"
        assert prof_103.i3_code == 103
        assert prof_103.state == "verified"
        assert prof_103.permissions["can_admin"] is True
        assert prof_103.permissions["can_manage_users"] is True

        assert prof_215.primary_role == "Fan"
        assert prof_215.i3_code == 215
        assert prof_215.permissions["can_admin"] is False
        assert prof_215.permissions["can_manage_users"] is False

        # Re-running execute detects already_swapped idempotently
        rerun = swap_user_ids(db.session, execute=True)
        assert rerun["status"] == "already_swapped"
        assert db.session.get(bm.User, 103).username == "I3oOoMeR"
        assert db.session.get(bm.User, 215).username == "!iThreei3!"

        db.session.remove()
        db.engine.dispose()


def test_swap_refuses_unexpected_usernames(tmp_path: Path):
    app = _create_isolated_app(tmp_path / "swap_mismatch.sqlite")
    with app.app_context():
        seed_catalog(db.session, update_existing=True)
        db.session.add_all(
            [
                bm.User(
                    id=103,
                    username="SomeoneElse",
                    email="other103@example.test",
                    password_hash="x",
                    is_admin=True,
                ),
                bm.User(
                    id=215,
                    username="I3oOoMeR",
                    email="i3ooomer@example.test",
                    password_hash="y",
                    is_admin=False,
                ),
            ]
        )
        db.session.commit()

        with pytest.raises(ValueError, match="Unexpected usernames"):
            swap_user_ids(db.session, execute=True)

        assert db.session.get(bm.User, 103).username == "SomeoneElse"
        assert db.session.get(bm.User, 215).username == "I3oOoMeR"

        db.session.remove()
        db.engine.dispose()


def test_swap_atomic_rollback_and_token_invalidation(tmp_path: Path):
    app = _create_isolated_app(tmp_path / "swap_rollback.sqlite")
    with app.app_context():
        _seed_swap_fixture(db.session)
        u103 = db.session.get(bm.User, 103)
        u215 = db.session.get(bm.User, 215)
        u103.remember_token = "rem-103"
        u103.session_token = "sess-103"
        u215.remember_token = "rem-215"
        u215.verification_token = "ver-215"
        db.session.commit()

        # Simulated failure rolls back ALL IDs, FKs, and tokens
        with pytest.raises(RuntimeError, match="Simulated mid-swap failure"):
            swap_user_ids(db.session, execute=True, simulate_error=True)

        db.session.expire_all()
        assert db.session.get(bm.User, 103).username == "!iThreei3!"
        assert db.session.get(bm.User, 103).remember_token == "rem-103"
        assert (db.session.get(bm.User, 103).session_version or 0) == 0
        assert db.session.get(bm.User, 215).username == "I3oOoMeR"
        assert (db.session.get(bm.User, 215).session_version or 0) == 0
        assert db.session.get(EconomicsOrder, 1).user_id == 215
        assert db.session.get(bm.ActionBlock, 1).actor_user_id == 103

        # Clean execute invalidates DB tokens and bumps session_version on both swapped accounts
        res = swap_user_ids(db.session, execute=True)
        assert res["status"] == "executed"
        assert res["tokens_invalidated_rows"] == 2
        db.session.expire_all()
        swapped_103 = db.session.get(bm.User, 103)
        swapped_215 = db.session.get(bm.User, 215)
        assert swapped_103.username == "I3oOoMeR"
        assert swapped_103.remember_token is None
        assert swapped_103.session_token is None
        assert swapped_103.verification_token is None
        assert swapped_103.session_version == 1
        assert swapped_215.username == "!iThreei3!"
        assert swapped_215.remember_token is None
        assert swapped_215.session_token is None
        assert swapped_215.session_version == 1

        db.session.remove()
        db.engine.dispose()
