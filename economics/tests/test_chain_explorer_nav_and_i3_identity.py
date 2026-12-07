from __future__ import annotations

from datetime import datetime
from pathlib import Path
from types import SimpleNamespace

import pytest
from flask import render_template
from jinja2 import ChoiceLoader, DictLoader, FileSystemLoader

import blueprint_files.i3_bp as i3_bp_mod

PROJECT_ROOT = Path(__file__).resolve().parents[2]
TEMPLATES_DIR = PROJECT_ROOT / "templates"


def _configure_test_templates(app):
    app.jinja_loader = ChoiceLoader(
        [
            DictLoader(
                {
                    "base.html": (
                        "<!DOCTYPE html><html><head>"
                        "<title>{% block title %}{% endblock %}</title>"
                        "{% block mobile_page_css %}{% endblock %}"
                        "</head><body class=\"{% block page_body_class %}{% endblock %}\">"
                        "{% block content %}{% endblock %}</body></html>"
                    ),
                    "macros/i18n.html": "{% macro ti(key) %}{{ key }}{% endmacro %}",
                }
            ),
            FileSystemLoader(str(TEMPLATES_DIR)),
        ]
    )
    app.jinja_env.globals["_"] = lambda key, **kwargs: key
    app.jinja_env.globals["current_user"] = SimpleNamespace(
        id=1, username="alice", is_authenticated=True, is_admin=False
    )
    app.jinja_env.globals["safe_csrf_token"] = lambda: "test-csrf"


def test_chain_explorer_nav_included_on_all_eight_explorer_families():
    expected_templates = [
        "I3lockchain_view.html",
        "track_blockchain.html",
        "track_blockchain_history.html",
        "blockchain_overview.html",
        "economic_history/birth_certificates.html",
        "economic_history/birth_certificate_detail.html",
        "economic_history/settlements.html",
        "economic_history/settlement_detail.html",
        "economic_history/inclusion_proof_explorer.html",
        "economic_history/protocol_twin.html",
        "proof_explorer/layout.html",
        "i3ank/i3ank.html",
        "guide/essence.html",
        "user_blockchain.html",
        "top_chainers.html",
        "i3/i3_users_directory.html",
        "i3/i3_user_chain.html",
    ]
    for rel in expected_templates:
        text = (TEMPLATES_DIR / rel).read_text(encoding="utf-8")
        assert "{% include 'partials/chain_explorer_nav.html' %}" in text, (
            f"{rel} must include partials/chain_explorer_nav.html"
        )

    user_chain_tpl = (TEMPLATES_DIR / "user_blockchain.html").read_text(encoding="utf-8")
    assert "user_blockchain.i3lockchain" not in user_chain_tpl


def test_chain_explorer_nav_renders_all_eight_links_and_active_state(app):
    _configure_test_templates(app)
    with app.test_request_context("/i3/users"):
        html = render_template("partials/chain_explorer_nav.html", chain_nav_active="i3_identity")

    for href in (
        "/I3lockchain",
        "/trackblockchain/",
        "/economic-history/birth-certificates",
        "/proof-explorer/",
        "/i3ank/",
        "/guide/",
        "/userchain/",
        "/i3/users",
    ):
        assert f'href="{href}"' in html

    assert 'class="chain-nav-link is-active" aria-current="page"' in html
    assert "chain_explorer_nav.css" in html


def test_i3_identity_chain_routes_filter_sort_and_render(app, monkeypatch):
    _configure_test_templates(app)
    app.config["LOGIN_DISABLED"] = True
    if i3_bp_mod.i3_bp.name not in app.blueprints:
        app.register_blueprint(i3_bp_mod.i3_bp)

    alice = SimpleNamespace(id=1, username="alice")
    bob = SimpleNamespace(id=2, username="bob")
    carol = SimpleNamespace(id=3, username="carol")

    p_alice = SimpleNamespace(
        user_id=1,
        primary_role="Artist",
        i3_code=13,
        state="verified",
        trust_score=9.25,
        permissions={"can_stream": True, "can_upload": True, "can_trade": True},
        updated_at=datetime(2026, 11, 15, 12, 0, 0),
    )
    p_bob = SimpleNamespace(
        user_id=2,
        primary_role="Artist",
        i3_code=21,
        state="probation",
        trust_score=3.50,
        permissions={"can_stream": True, "can_upload": False, "can_trade": True},
        updated_at=datetime(2026, 11, 14, 12, 0, 0),
    )
    p_carol = SimpleNamespace(
        user_id=3,
        primary_role="Fan",
        i3_code=313,
        state="active",
        trust_score=6.00,
        permissions={"can_stream": True, "can_upload": False, "can_trade": True},
        updated_at=datetime(2026, 11, 13, 12, 0, 0),
    )

    all_profiles = [p_alice, p_bob, p_carol]
    users_map = {1: alice, 2: bob, 3: carol}

    class _FakeUserQuery:
        @staticmethod
        def filter(*_args, **_kwargs):
            return SimpleNamespace(all=lambda: list(users_map.values()))

        @staticmethod
        def get_or_404(user_id):
            u = users_map[user_id]
            u.i3_profile = {1: p_alice, 2: p_bob, 3: p_carol}.get(user_id)
            return u

    monkeypatch.setattr(i3_bp_mod, "User", SimpleNamespace(id=SimpleNamespace(in_=lambda ids: None), query=_FakeUserQuery))
    monkeypatch.setattr(i3_bp_mod, "get_all_i3_profiles", lambda: list(all_profiles))
    monkeypatch.setattr(
        i3_bp_mod,
        "get_i3_users_by_role",
        lambda role: [p for p in all_profiles if p.primary_role == role],
    )
    monkeypatch.setattr(
        i3_bp_mod,
        "get_i3_users_by_state",
        lambda state: [p for p in all_profiles if p.state == state],
    )

    blocks = [
        SimpleNamespace(
            id=10,
            event_type="state_change",
            old_value=None,
            new_value={"state": "active"},
            reason="Initial profile creation",
            created_at=datetime(2026, 11, 10, 10, 0, 0),
            hash="a" * 64,
            previous_hash=None,
        ),
        SimpleNamespace(
            id=11,
            event_type="trust_update",
            old_value={"trust_score": 1.0},
            new_value={"trust_score": 9.25},
            reason="Verified creator milestone",
            created_at=datetime(2026, 11, 15, 11, 0, 0),
            hash="b" * 64,
            previous_hash="a" * 64,
        ),
    ]
    monkeypatch.setattr(i3_bp_mod, "get_user_i3_chain", lambda uid, limit=100: list(blocks))

    client = app.test_client()

    # Combined role + state filtering should return only bob (Artist + probation)
    resp = client.get("/i3/users?role=Artist&state=probation")
    assert resp.status_code == 200
    html = resp.get_data(as_text=True)
    assert "i3_identity_chain.css" in html
    assert "chain-explorer-nav" in html
    assert "bob" in html
    assert "alice" not in html
    assert "carol" not in html

    # Search query by username or i3_code
    resp_q = client.get("/i3/users?q=313")
    assert resp_q.status_code == 200
    html_q = resp_q.get_data(as_text=True)
    assert "carol" in html_q
    assert "alice" not in html_q

    # User chain page renders newest-first by default + cross-links + copy hash button
    resp_chain = client.get("/i3/user/1")
    assert resp_chain.status_code == 200
    chain_html = resp_chain.get_data(as_text=True)
    assert "i3_identity_chain.css" in chain_html
    assert "chain-explorer-nav" in chain_html
    assert 'href="/userchain/user/1"' in chain_html
    assert 'href="/i3/user/1"' in chain_html
    assert "Verified creator milestone" in chain_html
    assert chain_html.index("#11") < chain_html.index("#10")

    # Assets exist
    for asset in ("static/css/i3_identity_chain.css", "static/css/chain_explorer_nav.css"):
        full = PROJECT_ROOT / asset
        assert full.is_file() and full.stat().st_size > 200
