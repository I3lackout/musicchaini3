from __future__ import annotations

from datetime import datetime, timedelta
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace

import pytest
from flask import Flask
from flask_login import LoginManager

from blockchain_models import BlockModel, MusicChain, User, db
from blockchain_transaction import BlockchainTransaction
from itc_epoch_routes import register_itc_epoch_routes
from itc_epoch_system import ITCAllocationEntry, ITCEpochBlock, ITCEpochManager, ITCSourceEntry


PROJECT_ROOT = Path(__file__).resolve().parents[2]


class _TestUser:
    def __init__(self, user_id: int, username: str, is_admin: bool):
        self.id = user_id
        self.username = username
        self.is_admin = is_admin
        self.is_authenticated = True
        self.is_active = True
        self.is_anonymous = False

    def get_id(self) -> str:
        return str(self.id)


@pytest.fixture()
def itc_app(monkeypatch):
    app = Flask(
        __name__,
        template_folder=str(PROJECT_ROOT / "templates"),
        static_folder=str(PROJECT_ROOT / "static"),
    )
    app.config.update(
        SQLALCHEMY_DATABASE_URI="sqlite:///:memory:",
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
        SECRET_KEY="itc-epoch-test-secret",
        TESTING=True,
    )
    app.jinja_env.globals["_"] = lambda key, **kwargs: key
    app.jinja_env.globals["csrf_token"] = lambda: "test-csrf-token"

    login_manager = LoginManager(app)
    users = {
        "1": _TestUser(1, "admin_user", True),
        "2": _TestUser(2, "regular_user", False),
    }

    @login_manager.user_loader
    def load_user(user_id):
        return users.get(str(user_id))

    @app.route("/")
    def index():
        return "home"

    db.init_app(app)
    register_itc_epoch_routes(app)

    tables = [
        User.__table__,
        MusicChain.__table__,
        BlockModel.__table__,
        BlockchainTransaction.__table__,
        ITCEpochBlock.__table__,
        ITCSourceEntry.__table__,
        ITCAllocationEntry.__table__,
    ]

    with app.app_context():
        db.metadata.create_all(bind=db.engine, tables=tables)
        admin = User(id=1, username="admin_user", email="admin@example.com", password_hash="x", is_admin=True)
        regular = User(id=2, username="regular_user", email="user@example.com", password_hash="x", is_admin=False)
        treasury = MusicChain(id=1, musicchain_balance_itc=100.0)
        db.session.add_all([admin, regular, treasury])
        db.session.commit()

    yield app

    with app.app_context():
        db.session.remove()
        db.metadata.drop_all(bind=db.engine, tables=tables)


def _login_as(client, user_id: int):
    with client.session_transaction() as sess:
        sess["_user_id"] = str(user_id)
        sess["_fresh"] = True


def test_itc_epoch_root_and_non_admin_redirects(itc_app):
    non_admin_client = itc_app.test_client()
    _login_as(non_admin_client, 2)
    resp = non_admin_client.get("/itc-epoch/dashboard")
    assert resp.status_code == 302
    assert resp.headers["Location"].endswith("/")

    admin_client = itc_app.test_client()
    _login_as(admin_client, 1)
    root_resp = admin_client.get("/itc-epoch/")
    assert root_resp.status_code == 302
    assert "/itc-epoch/dashboard" in root_resp.headers["Location"]


def test_dashboard_links_and_epoch_detail_rendering(itc_app):
    client = itc_app.test_client()
    _login_as(client, 1)

    with itc_app.app_context():
        epoch = ITCEpochManager.create_epoch(
            time_start=datetime.utcnow() - timedelta(hours=1),
            time_end=datetime.utcnow() + timedelta(hours=23),
            created_by=1,
        )
        source = ITCEpochManager.add_source_entry(
            epoch.epoch_id,
            "PENTABLOCK_FEE",
            Decimal("25.50000000"),
            source_ref_id="pb-42",
            source_ref_type="pentablock",
        )
        epoch.calculate_totals()
        db.session.commit()
        epoch_id = epoch.epoch_id

    dash_resp = client.get("/itc-epoch/dashboard")
    assert dash_resp.status_code == 200
    html = dash_resp.get_data(as_text=True)

    # Category cards show human-readable labels and link to pre-selected create-allocation
    assert "Creator Pool" in html
    assert "musicchain_balance_itc" not in html
    assert "/itc-epoch/create-allocation?allocation_type=CREATOR_POOL" in html
    assert f"/itc-epoch/epoch/{epoch_id}" in html
    assert "/itc-epoch/visual" in html
    assert "/itc-epoch/epochs" in html

    # Visual dashboard links back to dashboard and epoch detail
    visual_resp = client.get("/itc-epoch/visual")
    assert visual_resp.status_code == 200
    visual_html = visual_resp.get_data(as_text=True)
    assert "/itc-epoch/dashboard" in visual_html
    assert f"/itc-epoch/epoch/{epoch_id}" in visual_html

    # Epoch detail displays nested epoch_summary.epoch fields and source entries
    detail_resp = client.get(f"/itc-epoch/epoch/{epoch_id}")
    assert detail_resp.status_code == 200
    detail_html = detail_resp.get_data(as_text=True)
    assert epoch_id in detail_html
    assert "25.50 ITC" in detail_html
    assert "PENTABLOCK_FEE" in detail_html
    assert "admin_user" in detail_html
    assert "closeCurrentEpoch" in detail_html


def test_create_close_allocate_approve_execute_finalize_flow(itc_app):
    client = itc_app.test_client()
    _login_as(client, 1)

    start_str = datetime.utcnow().strftime("%Y-%m-%dT%H:%M")
    end_str = (datetime.utcnow() + timedelta(hours=12)).strftime("%Y-%m-%dT%H:%M")

    create_resp = client.post(
        "/itc-epoch/create-epoch",
        data={"time_start": start_str, "time_end": end_str, "notes": "Test epoch"},
        follow_redirects=False,
    )
    assert create_resp.status_code == 302
    assert "/itc-epoch/epoch/epoch_" in create_resp.headers["Location"]
    epoch_id = create_resp.headers["Location"].rstrip("/").split("/")[-1]

    # Add inflow source so epoch has available ITC
    with itc_app.app_context():
        ITCEpochManager.add_source_entry(epoch_id, "MINT", Decimal("40.00000000"))
        epoch = ITCEpochBlock.query.filter_by(epoch_id=epoch_id).first()
        epoch.calculate_totals()
        db.session.commit()

    # Close epoch and verify persistence in DB
    close_resp = client.post(f"/itc-epoch/close-epoch/{epoch_id}")
    assert close_resp.status_code == 200
    assert close_resp.get_json()["success"] is True

    with itc_app.app_context():
        epoch = ITCEpochBlock.query.filter_by(epoch_id=epoch_id).first()
        assert epoch.status == "closed"

    # Epochs page contains CSRF token and links to detail
    epochs_resp = client.get("/itc-epoch/epochs")
    assert epochs_resp.status_code == 200
    epochs_html = epochs_resp.get_data(as_text=True)
    assert 'name="csrf-token"' in epochs_html
    assert "X-CSRFToken" in epochs_html
    assert f"/itc-epoch/epoch/{epoch_id}" in epochs_html

    # Create allocation page lists closed epoch and recipient_type field
    alloc_get = client.get(f"/itc-epoch/create-allocation?epoch_id={epoch_id}&allocation_type=CREATOR_POOL")
    assert alloc_get.status_code == 200
    alloc_html = alloc_get.get_data(as_text=True)
    assert epoch_id in alloc_html
    assert 'name="recipient_type"' in alloc_html
    assert "Creator Pool" in alloc_html

    # Submit allocation on closed epoch and verify redirect to epoch detail
    alloc_post = client.post(
        "/itc-epoch/create-allocation",
        data={
            "epoch_id": epoch_id,
            "allocation_type": "CREATOR_POOL",
            "recipient_type": "pool",
            "amount_itc": "15.0",
            "title": "Creator Payout",
            "description": "Weekly pool",
        },
        follow_redirects=False,
    )
    assert alloc_post.status_code == 302
    assert alloc_post.headers["Location"].endswith(f"/itc-epoch/epoch/{epoch_id}")

    with itc_app.app_context():
        alloc = ITCAllocationEntry.query.filter_by(allocation_type="CREATOR_POOL").first()
        assert alloc is not None
        alloc_id = alloc.id

    # Approve and execute allocation
    approve_resp = client.post(f"/itc-epoch/approve-allocation/{alloc_id}")
    assert approve_resp.status_code == 200
    assert approve_resp.get_json()["success"] is True

    exec_resp = client.post(f"/itc-epoch/execute-allocation/{alloc_id}")
    assert exec_resp.status_code == 200
    assert exec_resp.get_json()["success"] is True

    # Finalize epoch and verify net treasury update (100 + 40 - 15 = 125)
    finalize_resp = client.post(f"/itc-epoch/finalize-epoch/{epoch_id}")
    assert finalize_resp.status_code == 200
    finalize_json = finalize_resp.get_json()
    assert finalize_json["success"] is True
    assert finalize_json["treasury_balance_after"] == pytest.approx(125.0)
