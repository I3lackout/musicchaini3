"""
HTTP routes for economic VM proofs, audit status, and Proof Explorer API.
"""

from __future__ import annotations

import logging
from typing import Any, Callable

logger = logging.getLogger(__name__)


def register_economic_vm_routes(
    app: Any, db_session_getter: Callable[[], Any], *, api_type: str = "fastapi"
) -> None:
    """Register Merkle proof, audit, and epoch verification routes."""
    if api_type == "fastapi":
        _register_fastapi_routes(app, db_session_getter)
    else:
        _register_flask_routes(app, db_session_getter)


def _register_fastapi_routes(app: Any, db_session_getter: Callable[[], Any]) -> None:
    from fastapi.responses import JSONResponse

    from musicchain.adapters.merkle_proof_service import (
        get_account_proof,
        verify_account_proof_payload,
    )
    from musicchain.adapters.proof_explorer_service import (
        get_account_proof_payload,
        get_audit_status,
        get_cfcm_matrix_snapshot,
        get_epoch_detail,
        get_transition_proof_detail,
        list_epochs,
        list_recent_transition_proofs,
        list_transition_proofs,
        run_full_audit,
    )

    @app.get("/api/v1/proof/account/{account_id}")
    async def account_merkle_proof_route(account_id: str):
        session = db_session_getter()
        try:
            payload = get_account_proof_payload(session, account_id)
            status = 200 if payload.get("success") else 404
            return JSONResponse(status_code=status, content=payload)
        finally:
            try:
                session.close()
            except Exception:
                pass

    @app.post("/api/v1/proof/account/verify")
    async def verify_account_merkle_proof_route(body: dict):
        result = verify_account_proof_payload(body)
        return JSONResponse(content=result)

    @app.get("/api/proof/account/{account_id}")
    async def account_merkle_proof_alias(account_id: str):
        return await account_merkle_proof_route(account_id)

    @app.get("/api/v1/audit/status")
    async def audit_status_route():
        session = db_session_getter()
        try:
            return JSONResponse(content=get_audit_status(session))
        finally:
            try:
                session.close()
            except Exception:
                pass

    @app.post("/api/v1/audit/replay")
    async def audit_replay_route():
        session = db_session_getter()
        try:
            return JSONResponse(content=run_full_audit(session))
        finally:
            try:
                session.close()
            except Exception:
                pass

    @app.get("/api/v1/epochs")
    async def epochs_list_route():
        session = db_session_getter()
        try:
            return JSONResponse(content={"epochs": list_epochs(session)})
        finally:
            try:
                session.close()
            except Exception:
                pass

    @app.get("/api/v1/epochs/{epoch_id}")
    async def epoch_detail_route(epoch_id: int):
        session = db_session_getter()
        try:
            payload = get_epoch_detail(session, epoch_id)
            status = 200 if payload.get("success") else 404
            return JSONResponse(status_code=status, content=payload)
        finally:
            try:
                session.close()
            except Exception:
                pass

    @app.get("/api/v1/epochs/{epoch_id}/proofs")
    async def epoch_proofs_route(epoch_id: int, start: int = 1, end: int = 0, limit: int = 100):
        session = db_session_getter()
        try:
            from musicchain.adapters.economic_vm_persistence import load_epoch_seal

            seal = load_epoch_seal(session, epoch_id)
            if not seal:
                return JSONResponse(status_code=404, content={"error": "epoch not found"})
            meta = seal.get("metadata", {})
            chain_start = start or int(meta.get("chain_start", 1))
            chain_end = end or int(meta.get("chain_end", seal.get("edge_sequence", 0)))
            return JSONResponse(
                content=list_transition_proofs(
                    session, start=chain_start, end=chain_end, limit=limit
                )
            )
        finally:
            try:
                session.close()
            except Exception:
                pass

    @app.get("/api/v1/proof/transition/{edge_sequence}")
    async def transition_proof_route(edge_sequence: int):
        session = db_session_getter()
        try:
            payload = get_transition_proof_detail(session, edge_sequence)
            status = 200 if payload.get("success") else 404
            return JSONResponse(status_code=status, content=payload)
        finally:
            try:
                session.close()
            except Exception:
                pass

    @app.get("/api/v1/proofs/recent")
    async def recent_transition_proofs_route(limit: int = 20):
        session = db_session_getter()
        try:
            return JSONResponse(content=list_recent_transition_proofs(session, limit=limit))
        finally:
            try:
                session.close()
            except Exception:
                pass

    @app.get("/api/v1/cfcm/matrix")
    async def cfcm_matrix_route():
        return JSONResponse(content=get_cfcm_matrix_snapshot())


def _register_flask_routes(app: Any, db_session_getter: Callable[[], Any]) -> None:
    from flask import jsonify, request

    from musicchain.adapters.merkle_proof_service import verify_account_proof_payload
    from musicchain.adapters.proof_explorer_service import (
        get_account_proof_payload,
        get_audit_status,
        get_cfcm_matrix_snapshot,
        get_epoch_detail,
        get_transition_proof_detail,
        list_epochs,
        list_recent_transition_proofs,
        list_transition_proofs,
        run_full_audit,
    )

    @app.route("/api/v1/proof/account/<account_id>", methods=["GET"])
    @app.route("/api/proof/account/<account_id>", methods=["GET"])
    def account_merkle_proof_route(account_id: str):
        session = db_session_getter()
        try:
            payload = get_account_proof_payload(session, account_id)
            status = 200 if payload.get("success") else 404
            return jsonify(payload), status
        finally:
            try:
                session.close()
            except Exception:
                pass

    @app.route("/api/v1/proof/account/verify", methods=["POST"])
    def verify_account_merkle_proof_route():
        body = request.get_json(silent=True) or {}
        return jsonify(verify_account_proof_payload(body))

    @app.route("/api/v1/audit/status", methods=["GET"])
    def audit_status_route():
        session = db_session_getter()
        try:
            return jsonify(get_audit_status(session))
        finally:
            try:
                session.close()
            except Exception:
                pass

    @app.route("/api/v1/audit/replay", methods=["POST"])
    def audit_replay_route():
        session = db_session_getter()
        try:
            return jsonify(run_full_audit(session))
        finally:
            try:
                session.close()
            except Exception:
                pass

    @app.route("/api/v1/epochs", methods=["GET"])
    def epochs_list_route():
        session = db_session_getter()
        try:
            return jsonify({"epochs": list_epochs(session)})
        finally:
            try:
                session.close()
            except Exception:
                pass

    @app.route("/api/v1/epochs/<int:epoch_id>", methods=["GET"])
    def epoch_detail_route(epoch_id: int):
        session = db_session_getter()
        try:
            payload = get_epoch_detail(session, epoch_id)
            status = 200 if payload.get("success") else 404
            return jsonify(payload), status
        finally:
            try:
                session.close()
            except Exception:
                pass

    @app.route("/api/v1/epochs/<int:epoch_id>/proofs", methods=["GET"])
    def epoch_proofs_route(epoch_id: int):
        session = db_session_getter()
        try:
            from musicchain.adapters.economic_vm_persistence import load_epoch_seal

            seal = load_epoch_seal(session, epoch_id)
            if not seal:
                return jsonify({"error": "epoch not found"}), 404
            meta = seal.get("metadata", {})
            start = int(request.args.get("start") or meta.get("chain_start", 1))
            end = int(
                request.args.get("end") or meta.get("chain_end", seal.get("edge_sequence", 0))
            )
            limit = int(request.args.get("limit", 100))
            return jsonify(list_transition_proofs(session, start=start, end=end, limit=limit))
        finally:
            try:
                session.close()
            except Exception:
                pass

    @app.route("/api/v1/proof/transition/<int:edge_sequence>", methods=["GET"])
    def transition_proof_route(edge_sequence: int):
        session = db_session_getter()
        try:
            payload = get_transition_proof_detail(session, edge_sequence)
            status = 200 if payload.get("success") else 404
            return jsonify(payload), status
        finally:
            try:
                session.close()
            except Exception:
                pass

    @app.route("/api/v1/proofs/recent", methods=["GET"])
    def recent_transition_proofs_route():
        session = db_session_getter()
        try:
            limit = int(request.args.get("limit", 20))
            return jsonify(list_recent_transition_proofs(session, limit=limit))
        finally:
            try:
                session.close()
            except Exception:
                pass

    @app.route("/api/v1/cfcm/matrix", methods=["GET"])
    def cfcm_matrix_route():
        return jsonify(get_cfcm_matrix_snapshot())
