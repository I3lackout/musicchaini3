"""Regression tests for Desktop Finance Cleanup V1.

Verifies:
1. External exchange assets (MONEY/EUR, BTC, USDT) are blocked across iX3 Bridge,
   MusicChain Trade Console, and P2P Trading Market.
2. External crypto exchange (/ix3_sc_tunnel/exchange/crypto), off-ramp
   (/ix3_sc_tunnel/exchange with action=offramp), and crypto top-up endpoints
   (/topup/crypto, /topup/crypto/verify) are disabled server-side (HTTP 403 / ValueError).
3. Internal McCC / FUEL / GAS / ITC / MC conversions, swaps, and P2P trades continue
   to work and record accurate ledger entries.
4. Historical transaction records (TradeHistory, MusicChainLog) remain intact.
5. Desktop/Web Revolut checkout (/api/economics/orders) remains active for platform products.
6. Desktop templates and JS files contain no hidden or residual crypto top-up / off-ramp UI.
"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from pathlib import Path

import pytest
from flask_login import LoginManager, UserMixin

import blockchain_models as bm
import hybrid_bridge as hb
import hybrid_bridge_models as hbm
from blueprint_files.ix3_bp import ALLOWED_ASSETS, CRYPTO_ASSETS, TRACKED_ASSETS, ix3_bp
from economics import register_economics, service as econ_service
from economics.catalog import seed_catalog
from extensions import db
from routes.cash.exchange import register_cash_exchange_routes
from routes.crypto.crypto_complete import crypto_bp as crypto_complete_bp
from routes.crypto.crypto_routes import (
    topup_crypto as legacy_topup_crypto,
    verify_crypto_payment as legacy_verify_crypto_payment,
)
from routes.trading.analytics import TRADE_ANALYTICS_RESOURCES, build_trade_analytics
from routes.trading.market import VALID_RESOURCES, trading_bp

PROJECT_ROOT = Path(__file__).resolve().parents[2]


class _TestUser(bm.User, UserMixin):
    pass


@pytest.fixture()
def finance_app(app):
    """Configure isolated Flask test app with auth, iX3, trading, cash, crypto, and economics."""
    for model in (
        bm.User,
        bm.MusicChain,
        bm.MusicChainOnchainTreasury,
        bm.TradeOffer,
        bm.TradeHistory,
        bm.MusicChainLog,
        bm.Notification,
        bm.BlockModel,
        bm.TransactionModel,
        hbm.IX3RuleSet,
        hbm.IX3SmartContract,
        hbm.IX3ConsensusNode,
        hbm.IX3ConsensusEvent,
        hbm.IX3TunnelExchange,
        hbm.IX3ChunkTracker,
        hbm.IX3ChunkRecord,
        hbm.IX3ChunkAuditLog,
        hbm.IX3SwapLog,
        hbm.BridgeTransaction,
    ):
        model.__table__.create(bind=db.engine, checkfirst=True)

    login_manager = LoginManager()
    login_manager.init_app(app)

    @login_manager.user_loader
    def _load_user(user_id: str):
        return db.session.get(bm.User, int(user_id))

    if "ix3_bp" not in app.blueprints:
        app.register_blueprint(ix3_bp)
    if "trading" not in app.blueprints:
        app.register_blueprint(trading_bp)
    if "crypto" not in app.blueprints:
        app.register_blueprint(crypto_complete_bp)

    app.add_url_rule("/topup/crypto", "root_topup_crypto", legacy_topup_crypto, methods=["POST"])
    app.add_url_rule(
        "/topup/crypto/verify",
        "root_verify_crypto_payment",
        legacy_verify_crypto_payment,
        methods=["POST"],
    )

    from flask import Blueprint

    cash_test_bp = Blueprint("cash_test_bp", __name__, url_prefix="/cash")
    register_cash_exchange_routes(cash_test_bp)
    app.register_blueprint(cash_test_bp)

    register_economics(app)
    return app


@pytest.fixture()
def seeded_users(finance_app):
    """Create two test users and MusicChain treasury row."""
    mc = bm.MusicChain(
        id=1,
        musicchain_balance_money=0.0,
        musicchain_balance_mccc=5000.0,
        musicchain_balance_fuel=5000.0,
        musicchain_balance_gas=5000.0,
        musicchain_balance_itc=100.0,
    )
    alice = bm.User(
        id=101,
        username="alice_pioneer",
        email="alice@example.test",
        password_hash="x",
        badge="Gold",
        mccc_balance=Decimal("500.0"),
        fuel_balance=Decimal("300.0"),
        gas_balance=Decimal("300.0"),
        itc_balance=Decimal("10.0"),
        mc_balance=Decimal("50.0"),
        money_balance=Decimal("25.0"),
        pinteraction_balance=50,
        tinteraction_balance=50,
    )
    bob = bm.User(
        id=102,
        username="bob_creator",
        email="bob@example.test",
        password_hash="x",
        badge="Silver",
        mccc_balance=Decimal("200.0"),
        fuel_balance=Decimal("200.0"),
        gas_balance=Decimal("200.0"),
        itc_balance=Decimal("5.0"),
        mc_balance=Decimal("20.0"),
        money_balance=Decimal("10.0"),
        pinteraction_balance=50,
        tinteraction_balance=50,
    )
    db.session.add_all([mc, alice, bob])
    db.session.commit()
    return {"mc": mc, "alice": alice, "bob": bob}


def _login(client, user_id: int) -> None:
    with client.session_transaction() as sess:
        sess["_user_id"] = str(user_id)
        sess["_fresh"] = True


def test_ix3_allowed_assets_exclude_money_btc_usdt():
    assert TRACKED_ASSETS == {"mccc", "fuel", "gas", "itc"}
    assert CRYPTO_ASSETS == set()
    assert ALLOWED_ASSETS == {"mccc", "fuel", "gas", "itc"}
    for blocked in ("money", "eur", "usd", "btc", "usdt", "eth", "sol"):
        assert blocked not in ALLOWED_ASSETS


def test_ix3_trade_api_blocks_external_pairs_and_allows_internal_settlement(
    finance_app, seeded_users
):
    client = finance_app.test_client()
    _login(client, seeded_users["alice"].id)

    # Blocked external assets must be rejected with 400
    for blocked_asset in ("money", "btc", "usdt", "eur"):
        resp = client.post(
            "/ix3_sc_tunnel/musicchain-trade/api/offers",
            json={
                "resource_from": blocked_asset,
                "amount_from": "10",
                "resource_to": "itc",
                "amount_to": "1",
            },
        )
        assert resp.status_code == 400
        assert "Unsupported asset pair" in resp.get_json()["error"]

        resp_reverse = client.post(
            "/ix3_sc_tunnel/musicchain-trade/api/offers",
            json={
                "resource_from": "itc",
                "amount_from": "1",
                "resource_to": blocked_asset,
                "amount_to": "10",
            },
        )
        assert resp_reverse.status_code == 400

    # Internal McCC -> ITC offer creation & settlement must succeed
    create_resp = client.post(
        "/ix3_sc_tunnel/musicchain-trade/api/offers",
        json={
            "resource_from": "mccc",
            "amount_from": "20",
            "resource_to": "itc",
            "amount_to": "0.1",
        },
    )
    assert create_resp.status_code == 201
    offer_id = create_resp.get_json()["offer"]["id"]

    accept_resp = client.post(f"/ix3_sc_tunnel/musicchain-trade/api/offers/{offer_id}/accept")
    assert accept_resp.status_code == 200
    payload = accept_resp.get_json()
    assert payload["offer"]["status"] == "accepted"

    alice = db.session.get(bm.User, seeded_users["alice"].id)
    assert Decimal(str(alice.mccc_balance)) == Decimal("480.0")
    assert Decimal(str(alice.itc_balance)) == Decimal("10.1")


def test_ix3_crypto_desk_and_offramp_are_blocked_server_side(finance_app, seeded_users):
    client = finance_app.test_client()
    _login(client, seeded_users["alice"].id)

    # 1. /ix3_sc_tunnel/exchange/crypto must return 403
    crypto_resp = client.post(
        "/ix3_sc_tunnel/exchange/crypto",
        json={"token": "itc", "amount": "1", "asset": "USDT", "address": "0x123"},
    )
    assert crypto_resp.status_code == 403
    assert "disabled" in crypto_resp.get_json()["error"].lower()

    # 2. /ix3_sc_tunnel/exchange with action=offramp must return 403
    offramp_resp = client.post(
        "/ix3_sc_tunnel/exchange",
        json={"action": "offramp", "amount": "1", "asset": "USDT", "contact": "@alice"},
    )
    assert offramp_resp.status_code == 403
    assert "off-ramp is disabled" in offramp_resp.get_json()["error"].lower()

    # 3. Direct service calls in hybrid_bridge must also raise ValueError
    with pytest.raises(ValueError, match="disabled"):
        hb.ix3_exchange_crypto(seeded_users["alice"].id, "itc", Decimal("1"), asset="BTC")

    with pytest.raises(ValueError, match="disabled"):
        hb.bridge_itc_exchange(seeded_users["alice"].id, "offramp", Decimal("1"), asset="USDT")


def test_ix3_internal_conversions_and_valuations_work(finance_app, seeded_users):
    client = finance_app.test_client()
    _login(client, seeded_users["alice"].id)

    # Internal tunnel convert (McCC -> ITC) via /ix3_sc_tunnel/exchange
    conv_resp = client.post(
        "/ix3_sc_tunnel/exchange",
        json={"action": "convert", "amount": "10", "notes": "internal forge"},
    )
    assert conv_resp.status_code == 200
    data = conv_resp.get_json()
    assert data["exchange"]["status"] == "settled"
    assert Decimal(data["exchange"]["itc"]) > 0

    # Valuations in snapshot must use internal ratios without EUR valuation
    valuations = data["snapshot"]["valuations"]
    assert "eur" not in valuations
    assert "mccc" in valuations
    assert "fuel" in valuations
    assert "gas" in valuations
    assert "mccc_per_itc" in valuations


def test_trading_market_blocks_money_and_preserves_internal_trades_and_history(
    finance_app, seeded_users
):
    assert "money" not in VALID_RESOURCES
    assert "money" not in TRADE_ANALYTICS_RESOURCES

    # Seed a historical money trade to verify historical records are never deleted or broken
    legacy_trade = bm.TradeHistory(
        user_from_id=seeded_users["alice"].id,
        user_to_id=seeded_users["bob"].id,
        resource_from="money",
        amount_from=15.0,
        resource_to="mccc",
        amount_to=150.0,
        traded_at=datetime(2026, 11, 1, 12, 0),
    )
    db.session.add(legacy_trade)
    db.session.commit()

    client = finance_app.test_client()
    _login(client, seeded_users["alice"].id)

    # Creating a money offer via API must be rejected with 400
    bad_resp = client.post(
        "/api/create-offer",
        json={
            "resource_from": "money",
            "amount_from": "10",
            "resource_to": "mccc",
            "amount_to": "100",
        },
    )
    assert bad_resp.status_code == 400
    assert bad_resp.get_json()["success"] is False

    # Creating an internal McCC -> FUEL offer must succeed
    good_resp = client.post(
        "/api/create-offer",
        json={
            "resource_from": "mccc",
            "amount_from": "10",
            "resource_to": "fuel",
            "amount_to": "30",
        },
    )
    assert good_resp.status_code == 200
    offer_id = good_resp.get_json()["offer"]["id"]

    # Bob accepts Alice's internal offer
    _login(client, seeded_users["bob"].id)
    accept_resp = client.post("/api/accept-offer", json={"offer_id": offer_id})
    assert accept_resp.status_code == 200
    assert accept_resp.get_json()["success"] is True

    # Historical trade count must include both the legacy trade and the new internal trade
    all_trades = bm.TradeHistory.query.all()
    assert len(all_trades) == 2
    analytics = build_trade_analytics(all_trades)
    assert "money" not in analytics["resource_keys"]
    assert analytics["received_volume"]["mccc"] >= 150.0


def test_cash_internal_exchange_and_blocked_crypto_topup(finance_app, seeded_users):
    client = finance_app.test_client()
    _login(client, seeded_users["alice"].id)

    # Crypto top-up endpoints must return 403 across both /crypto/topup/* and /topup/*
    topup_resp = client.post("/crypto/topup/crypto", json={"amount": 50, "coin": "bitcoin"})
    assert topup_resp.status_code == 403

    verify_resp = client.post("/crypto/topup/crypto/verify", json={"amount": 50, "coin": "bitcoin"})
    assert verify_resp.status_code == 403

    root_topup_resp = client.post("/topup/crypto", json={"amount": 50, "coin": "bitcoin"})
    assert root_topup_resp.status_code == 403

    root_verify_resp = client.post("/topup/crypto/verify", json={"amount": 50, "coin": "bitcoin"})
    assert root_verify_resp.status_code == 403

    # Cash exchange must reject money/crypto and allow McCC <-> FUEL/GAS
    bad_cash = client.post(
        "/cash/exchange",
        json={"amount": "10", "from_currency": "money", "to_currency": "mccc"},
    )
    assert bad_cash.status_code == 400

    good_cash = client.post(
        "/cash/exchange",
        json={"amount": "10", "from_currency": "mccc", "to_currency": "fuel"},
    )
    assert good_cash.status_code == 200
    assert good_cash.get_json()["success"] is True


def test_desktop_economics_revolut_checkout_remains_functional(finance_app, seeded_users):
    seed_catalog(db.session)
    order = econ_service.create_order(
        seeded_users["alice"],
        "upload-pass-1",
        session=db.session,
    )
    attempt = econ_service.attach_payment_link(
        order,
        checkout_url="https://checkout.revolut.com/pay/test-desktop-order",
        external_id="rev-desktop-1",
        session=db.session,
    )
    assert attempt.checkout_url.startswith("https://checkout.revolut.com/")


def test_templates_and_js_have_no_crypto_topup_or_external_money_exchange():
    cash_html = (PROJECT_ROOT / "templates" / "cash.html").read_text(encoding="utf-8")
    assert "crypto-topup-form" not in cash_html
    assert "crypto-qr" not in cash_html
    assert "#balance-upgrade" not in cash_html
    assert "money_balance_32" not in cash_html

    cash_js = (PROJECT_ROOT / "static" / "js" / "cash.js").read_text(encoding="utf-8")
    assert "/topup/crypto" not in cash_js
    assert "crypto-topup-form" not in cash_js

    for tpl_name in ("ix3_overview.html", "iX3.html"):
        ix3_html = (PROJECT_ROOT / "templates" / tpl_name).read_text(encoding="utf-8")
        assert 'id="crypto-form"' not in ix3_html
        assert 'value="offramp"' not in ix3_html
        assert "exchange-valuation-eur" not in ix3_html

    mc_trade_html = (PROJECT_ROOT / "templates" / "ix3_musicchain_trade.html").read_text(
        encoding="utf-8"
    )
    assert "BTC / USDT" not in mc_trade_html
    assert "crypto_wallet" not in mc_trade_html

    market_html = (PROJECT_ROOT / "templates" / "trading_market.html").read_text(encoding="utf-8")
    assert 'value="money"' not in market_html
    assert "money_balance_32" not in market_html

    itc_html = (PROJECT_ROOT / "templates" / "itc_exchange.html").read_text(encoding="utf-8")
    assert 'value="crypto"' not in itc_html
    assert "buy_itc_with_crypto" not in itc_html

    app_py = (PROJECT_ROOT / "app.py").read_text(encoding="utf-8")
    assert 'return jsonify({"error": "Crypto top-up is disabled."}), 403' in app_py
    assert 'return jsonify({"success": False, "error": "Crypto top-up is disabled."}), 403' in app_py
