from __future__ import annotations

from decimal import Decimal
import importlib.util
import json
import sys
import types
from pathlib import Path
from types import SimpleNamespace

if importlib.util.find_spec("yaml") is None and "yaml" not in sys.modules:
    sys.modules["yaml"] = types.SimpleNamespace(safe_load=lambda *args, **kwargs: {})

if importlib.util.find_spec("cryptography") is None and "cryptography" not in sys.modules:
    _crypto = types.ModuleType("cryptography")
    _hazmat = types.ModuleType("cryptography.hazmat")
    _primitives = types.ModuleType("cryptography.hazmat.primitives")
    _hashes = types.ModuleType("cryptography.hazmat.primitives.hashes")
    _hashes.SHA256 = lambda: None
    _asym = types.ModuleType("cryptography.hazmat.primitives.asymmetric")
    _ec = types.ModuleType("cryptography.hazmat.primitives.asymmetric.ec")
    _ec.SECP256R1 = lambda: None
    _ec.ECDSA = lambda *a, **kw: None
    _padding = types.ModuleType("cryptography.hazmat.primitives.asymmetric.padding")
    _padding.PSS = lambda *a, **kw: None
    _padding.MGF1 = lambda *a, **kw: None
    _padding.PKCS1v15 = lambda *a, **kw: None
    _ser = types.ModuleType("cryptography.hazmat.primitives.serialization")
    _ser.Encoding = types.SimpleNamespace(PEM="PEM", DER="DER")
    _ser.PrivateFormat = types.SimpleNamespace(PKCS8="PKCS8")
    _ser.PublicFormat = types.SimpleNamespace(SubjectPublicKeyInfo="SPKI")
    _ser.NoEncryption = lambda: None
    _ser.load_pem_private_key = lambda *a, **kw: None
    _ser.load_pem_public_key = lambda *a, **kw: None
    _exc = types.ModuleType("cryptography.exceptions")
    _exc.InvalidSignature = type("InvalidSignature", (Exception,), {})
    for _name, _mod in (
        ("cryptography", _crypto),
        ("cryptography.hazmat", _hazmat),
        ("cryptography.hazmat.primitives", _primitives),
        ("cryptography.hazmat.primitives.hashes", _hashes),
        ("cryptography.hazmat.primitives.asymmetric", _asym),
        ("cryptography.hazmat.primitives.asymmetric.ec", _ec),
        ("cryptography.hazmat.primitives.asymmetric.padding", _padding),
        ("cryptography.hazmat.primitives.serialization", _ser),
        ("cryptography.exceptions", _exc),
    ):
        sys.modules[_name] = _mod

import pytest
from jinja2 import ChoiceLoader, DictLoader, FileSystemLoader

from musicchain.adapters.economic_vm_persistence import (
    persist_chain_accumulator_step,
    persist_epoch_seal,
    persist_transition_proof,
)
from musicchain.adapters.economic_vm_startup import reset_startup_audit_state
from musicchain.adapters.tia_rewards import ensure_state_snapshot_table
from musicchain.graph.economic_graph_models import EconNode, NodeType, TemporalEconState
from routes.proof_explorer.proof_explorer_routes import proof_explorer_bp
from sqlalchemy import text

PROJECT_ROOT = Path(__file__).resolve().parents[2]
TEMPLATES_DIR = PROJECT_ROOT / "templates"


@pytest.fixture()
def pe_client(app):
    reset_startup_audit_state()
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
                    )
                }
            ),
            FileSystemLoader(str(TEMPLATES_DIR)),
        ]
    )
    app.jinja_env.globals["_"] = lambda key, **kwargs: key
    app.jinja_env.globals["current_user"] = SimpleNamespace(is_authenticated=False, is_admin=False)
    app.jinja_env.globals["safe_csrf_token"] = lambda: "test-csrf"

    if proof_explorer_bp.name not in app.blueprints:
        app.register_blueprint(proof_explorer_bp)

    return app.test_client()


def test_proof_explorer_pages_render_and_static_assets_exist(pe_client):
    for path in (
        "/proof-explorer/",
        "/proof-explorer/epoch/1",
        "/proof-explorer/transition/1",
        "/proof-explorer/cfcm",
    ):
        resp = pe_client.get(path)
        assert resp.status_code == 200, f"{path} failed with {resp.status_code}"
        body = resp.get_data(as_text=True)
        assert "Pe Subtitle" not in body
        assert "proof_explorer.css" in body
        assert "chain-explorer-nav" in body

    index_html = pe_client.get("/proof-explorer/").get_data(as_text=True)
    assert "proof_explorer/common.js" in index_html
    assert "proof_explorer/index.js" in index_html
    assert "Account Merkle Proof" in index_html
    assert "mci3-premium" in index_html
    assert "musicchaini3_premium.css" in index_html

    base_html = (PROJECT_ROOT / "templates" / "base.html").read_text(encoding="utf-8")
    assert base_html.index('id="i3-domino-pe"') < base_html.index('id="i3-domino-rt"')

    for asset in (
        "static/css/proof_explorer.css",
        "static/js/proof_explorer/common.js",
        "static/js/proof_explorer/index.js",
        "static/js/proof_explorer/epoch_detail.js",
        "static/js/proof_explorer/transition_proof.js",
        "static/js/proof_explorer/cfcm.js",
    ):
        full = PROJECT_ROOT / asset
        assert full.is_file() and full.stat().st_size > 100, f"missing or empty asset: {asset}"


def test_proof_explorer_api_endpoints_empty_state(pe_client):
    status_resp = pe_client.get("/api/v1/audit/status")
    assert status_resp.status_code == 200
    status_data = status_resp.get_json()
    assert status_data["safe_mode"] is False
    assert status_data["startup_audit"]["success"] is True
    assert status_data["telemetry"]["epochs_finalized"] == 0
    assert status_data["telemetry"]["transition_proofs"] == 0

    replay_resp = pe_client.post("/api/v1/audit/replay")
    assert replay_resp.status_code == 200
    assert replay_resp.get_json()["success"] is True

    epochs_resp = pe_client.get("/api/v1/epochs")
    assert epochs_resp.status_code == 200
    assert epochs_resp.get_json()["epochs"] == []

    recent_resp = pe_client.get("/api/v1/proofs/recent")
    assert recent_resp.status_code == 200
    assert recent_resp.get_json()["proofs"] == []

    cfcm_resp = pe_client.get("/api/v1/cfcm/matrix")
    assert cfcm_resp.status_code == 200
    cfcm = cfcm_resp.get_json()
    assert "equivocation" in cfcm
    assert "replay_desync" in cfcm

    assert pe_client.get("/api/v1/epochs/999").status_code == 404
    assert pe_client.get("/api/v1/proof/transition/999").status_code == 404
    acct_404 = pe_client.get("/api/v1/proof/account/missing_user")
    assert acct_404.status_code == 404
    assert acct_404.get_json()["success"] is False


def test_proof_explorer_api_with_seeded_proof_and_merkle_verification(pe_client, session):
    persist_transition_proof(
        session,
        {
            "edge_sequence": 1,
            "pre_state_hash": "a" * 64,
            "post_state_hash": "b" * 64,
            "edge_hash": "c" * 64,
            "transition_hash": "d" * 64,
            "merkle_root": "e" * 64,
            "proof_data": {
                "delta": {"account:alice": {"MCCC": "10"}},
                "engine_version": "2.0",
                "kernel_version": "1.0",
            },
        },
        auto_commit=True,
    )
    persist_chain_accumulator_step(
        session,
        1,
        "d" * 64,
        "f" * 64,
        auto_commit=True,
    )
    persist_epoch_seal(
        session,
        {
            "epoch_id": 1,
            "snapshot_hash": "1" * 64,
            "snapshot_root": "2" * 64,
            "system_root": "3" * 64,
            "edge_sequence": 1,
            "finalized": True,
            "metadata": {"chain_start": 1, "chain_end": 1},
        },
        auto_commit=True,
    )

    state = TemporalEconState()
    state.nodes["alice"] = EconNode(
        id="alice",
        type=NodeType.USER,
        balances={
            "mccc": Decimal("42"),
            "fuel": Decimal("7"),
            "gas": Decimal("1"),
            "itc": Decimal("0"),
        },
    )
    ensure_state_snapshot_table(session)
    session.execute(
        text("""
            INSERT INTO economic_graph_state_snapshot (
                epoch_id, snapshot_at, edge_sequence, state_json, node_count, edge_count
            ) VALUES (
                1, '2026-11-15T12:00:00', 1, :state_json, 1, 1
            )
        """),
        {"state_json": json.dumps({"state": state.to_dict()})},
    )
    session.commit()

    recent_resp = pe_client.get("/api/v1/proofs/recent")
    assert recent_resp.status_code == 200
    assert recent_resp.get_json()["count"] == 1

    tx_resp = pe_client.get("/api/v1/proof/transition/1")
    assert tx_resp.status_code == 200
    tx_data = tx_resp.get_json()
    assert tx_data["success"] is True
    assert tx_data["verification"]["valid"] is True
    assert tx_data["proof"]["delta"] == {"account:alice": {"MCCC": "10"}}

    epochs_resp = pe_client.get("/api/v1/epochs")
    assert epochs_resp.status_code == 200
    assert len(epochs_resp.get_json()["epochs"]) == 1

    status_resp = pe_client.get("/api/v1/audit/status")
    assert status_resp.status_code == 200
    telemetry = status_resp.get_json()["telemetry"]
    assert telemetry["epochs_finalized"] == 1
    assert telemetry["transition_proofs"] == 1
    assert telemetry["latest_chain_root"] == "f" * 64

    acct_resp = pe_client.get("/api/v1/proof/account/alice")
    assert acct_resp.status_code == 200
    acct_data = acct_resp.get_json()
    assert acct_data["success"] is True
    assert acct_data["verified"] is True
    assert acct_data["balances"]["mccc"] == "42"

    verify_resp = pe_client.post("/api/v1/proof/account/verify", json=acct_data)
    assert verify_resp.status_code == 200
    verify_data = verify_resp.get_json()
    assert verify_data["success"] is True
    assert verify_data["verified"] is True
