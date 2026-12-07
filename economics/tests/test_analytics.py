from __future__ import annotations

import pytest
from sqlalchemy import BigInteger, Column, String, Float, Table

from extensions import db
from economics import register_economics
from economics.analytics import (
    EconomicsAnalyticsCache,
    compute_tfe_participation,
    get_user_economics_summary,
    get_platform_economics_summary,
    get_user_economics_ledger,
    simulate_economic_scenario,
    analytics_cache,
)
from economics.models import EconomicsOrder, OrderStatus, UploadEntitlement, EntitlementStatus


@pytest.fixture()
def client(app):
    register_economics(app)
    return app.test_client()


def test_analytics_cache_ttl_and_clear():
    cache = EconomicsAnalyticsCache(ttl=60)
    cache.set_user_summary(101, "95d", {"score": 0.75})

    hit = cache.get_user_summary(101, "95d")
    assert hit is not None
    assert hit["score"] == 0.75

    # Different timeframe is a miss
    assert cache.get_user_summary(101, "30d") is None

    # Clear user
    cache.clear(101)
    assert cache.get_user_summary(101, "95d") is None


def test_compute_tfe_participation_bounds(app, session):
    # Empty DB gives baseline participation
    res = compute_tfe_participation(999, session=session, window_days=95)
    assert 0.0 <= res["score"] <= 1.0
    assert 0.80 <= res["pricing_factor_c_tfe"] <= 1.00
    assert res["discount_pct"] >= 0.0
    assert isinstance(res["tier_label"], str)
    assert "listening" in res["factors"]
    assert "creator" in res["factors"]
    assert "engagement" in res["factors"]


def test_get_user_economics_summary_structure(app, session):
    # Dummy user mock
    class DummyUser:
        id = 42
        username = "alice"
        mccc_balance = 100.5
        fuel_balance = 15.0
        gas_balance = 22.0
        itc_balance = 3.0
        tier = "gold"

    summary = get_user_economics_summary(DummyUser, timeframe="95d", force_refresh=True, session=session)
    assert summary["user_id"] == 42
    assert summary["username"] == "alice"
    assert summary["balances"]["mccc"] == 100.5
    assert summary["balances"]["fuel"] == 15.0
    assert summary["tfe"]["membership"]["tier"] == "Gold"
    assert summary["tfe"]["membership"]["discount_pct"] == 7.5  # Gold = 750 bps
    assert "flows" in summary
    assert "orders" in summary
    assert "entitlements" in summary


def test_analytics_summary_endpoint(app, client):
    # Anonymous request without auth
    resp = client.get("/api/economics/analytics/summary")
    assert resp.status_code == 401
    data = resp.get_json()
    assert data["code"] == "auth_required"


def test_platform_analytics_endpoint_admin_gating(client, monkeypatch):
    # Anonymous request
    resp = client.get("/api/economics/admin/analytics/platform")
    assert resp.status_code == 403

    # Admin request via header token
    monkeypatch.setenv("ECONOMICS_ADMIN_TOKEN", "secret-token")
    resp = client.get(
        "/api/economics/admin/analytics/platform",
        headers={"X-Economics-Admin-Token": "secret-token"},
    )
    assert resp.status_code == 200
    data = resp.get_json()
    assert "summary" in data
    assert "supply" in data["summary"]
    assert "fiat" in data["summary"]


def test_get_user_economics_ledger_structure(app, session):
    ledger = get_user_economics_ledger(user_id=123, page=1, per_page=10, session=session)
    assert ledger["user_id"] == 123
    assert ledger["page"] == 1
    assert ledger["per_page"] == 10
    assert "items" in ledger
    assert "total_items" in ledger
    assert "total_pages" in ledger
    assert "has_next" in ledger
    assert "has_prev" in ledger


def test_simulate_economic_scenario_logic(app, session):
    res = simulate_economic_scenario(
        multipliers={
            "uploads_delta_pct": 25.0,
            "listening_delta_pct": 10.0,
            "fuel_burn_mult": 1.2,
            "creator_royalty_mult": 1.1,
        },
        horizon_days=45,
        session=session,
    )
    assert "scenario" in res
    assert res["scenario"]["horizon_days"] == 45
    assert res["scenario"]["uploads_delta_pct"] == 25.0
    assert "baseline_supply" in res
    assert "projected_final" in res
    assert res["projected_final"]["mccc"] > 0
    assert res["projected_final"]["eur_gross"] > 0
    assert "health" in res
    assert res["health"]["status"] in [
        "Optimal High-Velocity Growth",
        "Stable Equilibrium",
        "High FUEL Deficit Risk",
        "Expansionary Inflation",
    ]
    assert len(res["timeline"]) > 0


def test_personal_ledger_endpoint_auth_gating(client):
    resp = client.get("/api/economics/my/ledger")
    assert resp.status_code == 401
    assert resp.get_json()["code"] == "auth_required"


def test_admin_simulate_endpoint_gating_and_success(client, monkeypatch):
    # Anonymous request fails
    resp = client.post("/api/economics/admin/simulate", json={"horizon_days": 30})
    assert resp.status_code == 403

    # Authorized admin request succeeds
    monkeypatch.setenv("ECONOMICS_ADMIN_TOKEN", "super-secret")
    resp = client.post(
        "/api/economics/admin/simulate",
        json={"horizon_days": 30, "multipliers": {"uploads_delta_pct": 10.0}},
        headers={"X-Economics-Admin-Token": "super-secret"},
    )
    assert resp.status_code == 200
    data = resp.get_json()
    assert "simulation" in data
    assert data["simulation"]["scenario"]["horizon_days"] == 30


def test_swap_bridge_trade_ledger_and_flows(app, session):
    from hybrid_bridge_models import IX3SwapLog, BridgeTransaction
    from blockchain_models import TradeHistory, MusicChainLog
    from datetime import datetime

    user_id = 31

    # 1. Insert an AMM Swap: 0.0600 ITC -> 0.0660 MC
    swap = IX3SwapLog(
        id=1,
        user_id=user_id,
        from_symbol="ITC",
        to_symbol="MC",
        amount_in=0.0600,
        amount_out=0.0660,
        fee_bps=30.0,
        created_at=datetime.utcnow(),
    )
    session.add(swap)

    # 2. Insert a Bridge Ascend: 7.00 McCC -> 0.0671199 ITC
    bridge = BridgeTransaction(
        id=1,
        user_id=user_id,
        direction="ascend",
        mccc_used=7.00,
        fuel_used=0.0,
        gas_used=0.0,
        itc_generated=0.0671199,
        mc_generated=0.0671199,
        created_at=datetime.utcnow(),
    )
    session.add(bridge)

    # 3. Insert a P2P Trade: user gave 2 FUEL for 9 GAS
    trade = TradeHistory(
        id=1,
        user_from_id=user_id,
        user_to_id=106,
        resource_from="fuel",
        amount_from=2.0,
        resource_to="gas",
        amount_to=9.0,
        traded_at=datetime.utcnow(),
    )
    session.add(trade)

    # 4. Insert a MusicChainLog exchange
    mcl = MusicChainLog(
        id=1,
        user_id=user_id,
        reason="Exchange 5.0000 GAS ➡️ 1.0250 FUEL",
        fuel_delta=1.0250,
        gas_delta=-5.0000,
        mccc_delta=0.0,
        itc_delta=0.0,
        timestamp=datetime.utcnow(),
    )
    session.add(mcl)
    session.commit()

    # Test Ledger retrieval
    ledger = get_user_economics_ledger(user_id=user_id, page=1, per_page=20, session=session)
    items = ledger["items"]
    assert len(items) >= 4

    types_found = {it["type"] for it in items}
    assert "swap" in types_found
    assert "bridge" in types_found
    assert "trade" in types_found
    assert "resource_log" in types_found

    # Test filtering by "swap"
    swap_ledger = get_user_economics_ledger(user_id=user_id, resource="swap", session=session)
    for it in swap_ledger["items"]:
        assert it["type"] in ("swap", "bridge", "trade", "resource_log")

    # Test filtering by "mccc"
    mccc_ledger = get_user_economics_ledger(user_id=user_id, resource="mccc", session=session)
    assert any("MC" in it["delta_formatted"] or "MCCC" in it["delta_formatted"] or "McCC" in it["delta_formatted"] for it in mccc_ledger["items"])

    # Test Flows calculation
    class MockUser:
        id = user_id
        username = "I3LACKOUT"
        mccc_balance = 50.0
        fuel_balance = 10.0
        gas_balance = 20.0
        itc_balance = 1.0
        tier = "Citizen"

    summary = get_user_economics_summary(MockUser, timeframe="95d", force_refresh=True, session=session)
    flows = summary["flows"]

    # Verify ITC consumed from swap (0.0600) and earned from bridge (0.06712)
    assert flows["itc"]["consumed"] >= 0.0600
    assert flows["itc"]["earned"] >= 0.0671

    # Verify MC earned from swap (0.0660) and McCC consumed from bridge (7.00)
    assert flows["mccc"]["earned"] >= 0.0660
    assert flows["mccc"]["consumed"] >= 7.00

    # Verify FUEL and GAS flows from trade and MCL exchange
    assert flows["fuel"]["consumed"] >= 2.0  # from trade
    assert flows["fuel"]["earned"] >= 1.025  # from MCL exchange
    assert flows["gas"]["earned"] >= 9.0     # from trade
    assert flows["gas"]["consumed"] >= 5.0   # from MCL exchange

    # Verify Platform Summary macro stats
    plat = get_platform_economics_summary(timeframe="95d", force_refresh=True, session=session)
    part = plat["participation"]
    assert part["total_amm_swaps"] >= 1
    assert part["total_bridge_transactions"] >= 1
    assert part["total_peer_trades"] >= 1
