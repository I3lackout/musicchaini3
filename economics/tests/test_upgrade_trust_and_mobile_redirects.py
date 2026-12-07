from datetime import datetime, timezone
from types import SimpleNamespace
from urllib.parse import parse_qs, urlsplit

import pytest
from flask import Flask

from blockchain_models import TIER_ORDER
from musicchain.core import trust_block_engine, user_trust_ledger
from musicchain.economics.user_resource_distribution import (
    ledger_wallet_coherence,
    membership_adjusted_wallet,
)
from routes.app.mobile_app_routes import mobile_app_bp
from routes.tier.tier_functions import record_tier_upgrade


@pytest.mark.parametrize("old,new", zip(TIER_ORDER, TIER_ORDER[1:]))
def test_upgrade_cost_is_neutral_to_wallet_trust(old, new):
    user = SimpleNamespace(tier_history={"legacy": {old: "2025-01-01"}})
    cutoff = datetime(2026, 11, 13, tzinfo=timezone.utc)
    wallet = {"mccc": 9, "fuel": 4, "gas": 3}
    boundaries = {"boundaries": {"net_p33": 10, "net_p66": 15}}
    before = membership_adjusted_wallet(wallet, user, cutoff)
    before_score = ledger_wallet_coherence(before, boundaries)

    record_tier_upgrade(user, new, cutoff, previous_tier=old, costs={"mccc": 5, "fuel": 2})
    after = membership_adjusted_wallet({"mccc": 4, "fuel": 2, "gas": 3}, user, cutoff)
    assert after == before
    assert ledger_wallet_coherence(after, boundaries) == before_score

    further_loss = membership_adjusted_wallet({"mccc": -1, "fuel": 2, "gas": 3}, user, cutoff)
    assert ledger_wallet_coherence(further_loss, boundaries)[0] < before_score[0]


def test_score_uses_historical_blocks_and_retains_new_risk(monkeypatch):
    earned = SimpleNamespace(category="activity", score_delta=0.02)
    risk = SimpleNamespace(category="activity", score_delta=-5.0)
    blocks = [earned] * 600 + [risk]

    def load_blocks(user_id, *, limit=500):
        assert user_id == 33
        return blocks if limit is None else blocks[:limit]

    monkeypatch.setattr(trust_block_engine, "list_trust_blocks", load_blocks)
    result = trust_block_engine.evaluate_eligibility(SimpleNamespace(id=33), session=object(), bootstrap=False)
    assert result.block_count == 601
    assert result.trust_score == 7
    assert trust_block_engine.derive_trust_score(list(reversed(blocks))) == result.trust_score


def test_trust_policy_is_repeatable_at_fixed_cutoff(monkeypatch):
    ledger = user_trust_ledger
    cutoff = datetime(2026, 11, 13, tzinfo=timezone.utc)
    monkeypatch.setattr(ledger, "_daily_listen_counts", lambda *args: [0, 1, 2])
    monkeypatch.setattr(
        ledger, "_activity_aggregates",
        lambda *args: {"listens": 3, "likes": 1, "boosts": 0, "uploads": 1, "interactions": 0},
    )
    monkeypatch.setattr(ledger, "_economy_deltas", lambda *args: {"mccc": 3, "fuel": 1, "gas": 0})
    monkeypatch.setattr(ledger, "_chain_alignment", lambda *args: (1, []))
    session = SimpleNamespace(get=lambda *args: None)
    first = ledger.compute_trust_signals(session, 7, as_of=cutoff)
    assert ledger.compute_trust_signals(session, 7, as_of=cutoff) == first
    assert first["policy_version"] == ledger.TRUST_POLICY_VERSION


@pytest.fixture
def mobile_client():
    app = Flask(__name__)
    app.add_url_rule("/dashboard", "dashboard", lambda: "dashboard")
    app.register_blueprint(mobile_app_bp)
    return app.test_client()


@pytest.mark.parametrize("target", [
    "/app/home", "/app/open", "/app", "/%61pp/home", "/tracks/../app/home",
    "//example.test/elsewhere", r"/\example.test/elsewhere",
])
def test_pwa_home_exits_the_gateway(mobile_client, target):
    response = mobile_client.get("/app/home", query_string={"next": target}, follow_redirects=True)
    assert response.status_code == 200
    assert len(response.history) == 1
    assert response.request.path == "/dashboard"


def test_pwa_preserves_query_and_fragment(mobile_client):
    response = mobile_client.get("/app/home", query_string={"next": "/library?q=a+b&pwa=0#track"})
    target = urlsplit(response.location)
    assert target.path == "/library"
    assert parse_qs(target.query) == {"q": ["a b"], "pwa": ["1"], "mobile_app": ["1"]}
    assert target.fragment == "track"


def test_wallet_cohort_and_userchain_score_survive_upgrade(session, monkeypatch):
    from blockchain_models import User
    from musicchain.economics.user_resource_distribution import build_user_resource_distribution

    ledger = user_trust_ledger
    cutoff = datetime(2026, 11, 13, tzinfo=timezone.utc)
    users = [
        User(id=uid, username=f"test-{uid}", email=f"{uid}@example.test",
             password_hash="test", mccc_balance=balance, badge="Iron")
        for uid, balance in enumerate((3, 8, 10), start=1)
    ]
    session.add_all(users)
    session.flush()
    member = users[-1]
    monkeypatch.setattr(ledger, "_daily_listen_counts", lambda *args: [0, 1, 2])
    monkeypatch.setattr(
        ledger, "_activity_aggregates",
        lambda *args: {"listens": 3, "likes": 1, "boosts": 0, "uploads": 1, "interactions": 0},
    )
    monkeypatch.setattr(ledger, "_economy_deltas", lambda *args: {"mccc": 3, "fuel": 1, "gas": 0})
    monkeypatch.setattr(ledger, "_chain_alignment", lambda *args: (1, []))
    before = ledger.compute_trust_signals(session, member.id, as_of=cutoff)
    assert "ledger_top_tertile" in before["anomaly_flags"]
    trust_boundaries = build_user_resource_distribution(session, trust_as_of=cutoff)["boundaries"]

    member.mccc_balance -= 8
    member.badge = "Bronze"
    record_tier_upgrade(member, "Bronze", cutoff, previous_tier="Iron", costs={"mccc": 8})
    session.flush()
    assert build_user_resource_distribution(session, trust_as_of=cutoff)["boundaries"] == trust_boundaries
    assert ledger.compute_trust_signals(session, member.id, as_of=cutoff) == before

    member.mccc_balance -= 4
    session.flush()
    assert ledger.compute_trust_signals(session, member.id, as_of=cutoff)["trust_score"] < before["trust_score"]


def test_admin_trust_ledger_summary_counts_blocks(monkeypatch):
    blocks = [
        SimpleNamespace(block_index=i, event_type="ECONOMY_CLAIM", category="economy", score_delta=0.5, reason="ok", created_at=None, block_hash="abc")
        for i in range(36)
    ]
    monkeypatch.setattr(trust_block_engine, "list_trust_blocks", lambda user_id, limit=None: blocks)
    admin = SimpleNamespace(id=31, is_admin=True, is_superadmin=True)
    summary = trust_block_engine.trust_ledger_summary(admin)
    assert summary["trust_blocks"] == 36
    assert summary["positive_events"] == 36
    assert summary["negative_events"] == 0


def test_reciprocity_includes_received_creator_engagement(monkeypatch):
    ledger = user_trust_ledger
    cutoff = datetime(2026, 11, 14, tzinfo=timezone.utc)
    monkeypatch.setattr(ledger, "_daily_listen_counts", lambda *args: [0, 1, 2])
    monkeypatch.setattr(ledger, "_economy_deltas", lambda *args: {"mccc": 3, "fuel": 1, "gas": 0})
    monkeypatch.setattr(ledger, "_chain_alignment", lambda *args: (1, []))
    session = SimpleNamespace(get=lambda *args: None)

    monkeypatch.setattr(
        ledger,
        "_activity_aggregates",
        lambda *args: {
            "listens": 8,
            "likes": 2,
            "boosts": 0,
            "uploads": 0,
            "interactions": 2,
            "interactions_received": 4,
            "listens_received": 10,
        },
    )
    signals = ledger.compute_trust_signals(session, 31, as_of=cutoff)
    assert signals["interaction_reciprocity"] >= 0.90
