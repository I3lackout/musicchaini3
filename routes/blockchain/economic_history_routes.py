"""History API — query, compare, and replay verified economic history."""

from __future__ import annotations

import json
import logging

from datetime import timedelta

from flask import Blueprint, jsonify, render_template, request
from flask_login import login_required

from datetime_utils import today_berlin
from extensions import db
from hybrid_bridge_models import IX3ChunkRecord
from i3_blockchain_pipeline import I3Block, I3MainBlock
from musicchain.economics.birth_certificate import issue_birth_certificate
from musicchain.economics.layer_identity import compute_birth_certificate_hash
from musicchain.economics.certificate_identity import parse_certificate_serial

logger = logging.getLogger(__name__)

try:
    from musicchain.economics.inclusion_proof import (
        build_certificate_inclusion_proof,
        build_interaction_inclusion_proof,
        build_settlement_epoch_summary,
        find_chunk_by_proof_ref,
        resolve_inclusion_proof_query,
        verify_chunk_record,
    )
except ImportError as _inclusion_import_exc:
    logger.warning("inclusion_proof module unavailable: %s", _inclusion_import_exc)

    def build_certificate_inclusion_proof(session, certificate_id: int):
        return {"error": "Inclusion proof module not deployed on this server"}

    def build_interaction_inclusion_proof(session, interaction_hash: str, *, proof_ref=None):
        return {"error": "Inclusion proof module not deployed on this server"}

    def build_settlement_epoch_summary(session, epoch_id: int):
        return {"error": "Settlement summary module not deployed on this server"}

    def find_chunk_by_proof_ref(session, proof_ref: str):
        return None

    def resolve_inclusion_proof_query(session, query: str):
        return {"error": "Inclusion proof module not deployed on this server"}

    def verify_chunk_record(chunk):
        return {"error": "Inclusion proof module not deployed on this server"}

try:
    from musicchain.economics.protocol_twin import (
        ScenarioInput,
        collect_live_baseline,
        compare_scenarios,
        preset_scenarios,
        project_next_settlement_epoch,
        simulate_scenario,
    )
except ImportError as _twin_import_exc:
    logger.warning("protocol_twin module unavailable: %s", _twin_import_exc)

    def collect_live_baseline(session):
        return {}

    def compare_scenarios(baseline, scenarios):
        return {"baseline": baseline, "scenarios": []}

    def preset_scenarios(baseline):
        return {"baseline": baseline, "scenarios": []}

    def project_next_settlement_epoch(baseline):
        return {}

    def simulate_scenario(baseline, scenario):
        return {}

    class ScenarioInput:  # noqa: D106 — fallback stub when protocol_twin not deployed
        def __init__(self, **kwargs):
            self.__dict__.update(kwargs)

try:
    from musicchain.economics.ethereum_settlement import (
        SETTLEMENT_EPOCH_DAYS,
        completed_epoch_index,
        epoch_bounds,
        epoch_index_for_day,
        retry_ethereum_anchor,
        run_due_settlements,
    )
except ImportError as _settlement_import_exc:
    logger.warning("ethereum_settlement module unavailable: %s", _settlement_import_exc)
    SETTLEMENT_EPOCH_DAYS = 31

    def completed_epoch_index(today=None):
        return None

    def epoch_bounds(epoch_index: int):
        from datetime import date, timedelta
        start = date(2025, 1, 1) + timedelta(days=epoch_index * 31)
        return start, start + timedelta(days=31)

    def epoch_index_for_day(day):
        return 0

    def retry_ethereum_anchor(session, epoch_id: int):
        return {"error": "Settlement module not deployed"}

    def run_due_settlements(session, *, anchor=True):
        return []

try:
    from musicchain.models.economic_history_store import ITCBirthCertificate, EthereumSettlementEpoch
except ImportError as _store_import_exc:
    logger.error("economic_history_store unavailable: %s", _store_import_exc)
    ITCBirthCertificate = None  # type: ignore
    EthereumSettlementEpoch = None  # type: ignore

economic_history_bp = Blueprint("economic_history", __name__)


def _paginate(query, page: int, per_page: int):
    page = max(1, int(page or 1))
    per_page = max(1, min(int(per_page or 25), 100))
    total = query.count()
    rows = (
        query.order_by(ITCBirthCertificate.main_index.desc())
        .offset((page - 1) * per_page)
        .limit(per_page)
        .all()
    )
    return rows, {"page": page, "per_page": per_page, "total": total}


@economic_history_bp.route("/api/economic-history/birth-certificates")
def list_birth_certificates():
    page = request.args.get("page", type=int) or 1
    per_page = request.args.get("per_page", type=int) or 25
    query = db.session.query(ITCBirthCertificate)
    rows, meta = _paginate(query, page, per_page)
    return jsonify(
        {
            "certificates": [row.to_summary() for row in rows],
            "pagination": meta,
        }
    )


@economic_history_bp.route("/api/economic-history/birth-certificates/<int:certificate_id>")
def get_birth_certificate(certificate_id: int):
    row = db.session.get(ITCBirthCertificate, certificate_id)
    if not row:
        return jsonify({"error": "Birth certificate not found"}), 404
    return jsonify(row.to_detail())


@economic_history_bp.route("/api/economic-history/birth-certificates/by-main/<int:main_index>")
def get_birth_certificate_by_main(main_index: int):
    row = (
        db.session.query(ITCBirthCertificate)
        .filter_by(main_index=main_index)
        .first()
    )
    if not row:
        return jsonify({"error": "Birth certificate not found"}), 404
    return jsonify(row.to_detail())


@economic_history_bp.route("/api/economic-history/inclusion-proof/lookup", methods=["POST"])
def inclusion_proof_lookup():
    payload = request.get_json(silent=True) or {}
    query = (payload.get("query") or request.args.get("q") or "").strip()
    result = resolve_inclusion_proof_query(db.session, query)
    if result.get("error") and "query_type" not in result:
        return jsonify(result), 400
    if result.get("error"):
        return jsonify(result), 404
    return jsonify(result)


@economic_history_bp.route("/economic-history/inclusion-proof", strict_slashes=False)
@login_required
def inclusion_proof_explorer_page():
    initial_query = (request.args.get("q") or "").strip()
    return render_template(
        "economic_history/inclusion_proof_explorer.html",
        title="Inclusion Proof Explorer",
        initial_query=initial_query,
    )


@economic_history_bp.route("/api/economic-history/inclusion-proof/<path:interaction_hash>")
def interaction_inclusion_proof(interaction_hash: str):
    return jsonify(build_interaction_inclusion_proof(db.session, interaction_hash))


@economic_history_bp.route("/api/economic-history/inclusion-proof/by-proof-ref/<proof_ref>")
def interaction_inclusion_proof_by_ref(proof_ref: str):
    chunk = find_chunk_by_proof_ref(db.session, proof_ref)
    if not chunk:
        return jsonify({"error": "Chunk not found for proof reference"}), 404
    hashes = chunk.interaction_hashes_json or []
    interaction_hash = hashes[0] if hashes else ""
    return jsonify(
        build_interaction_inclusion_proof(
            db.session,
            interaction_hash,
            proof_ref=proof_ref,
        )
    )


@economic_history_bp.route("/api/economic-history/chunks/<int:chunk_id>/verify")
def verify_chunk_identity(chunk_id: int):
    row = db.session.get(IX3ChunkRecord, chunk_id)
    if not row:
        return jsonify({"error": "Chunk not found"}), 404
    payload = verify_chunk_record(row)
    payload["chunk_id"] = chunk_id
    payload["interaction_hashes"] = row.interaction_hashes_json or []
    return jsonify(payload)


@economic_history_bp.route("/api/economic-history/birth-certificates/<int:certificate_id>/inclusion-proof")
def birth_certificate_inclusion_proof(certificate_id: int):
    return jsonify(build_certificate_inclusion_proof(db.session, certificate_id))


@economic_history_bp.route("/api/economic-history/birth-certificates/by-serial/<path:serial>")
def get_birth_certificate_by_serial(serial: str):
    main_index = parse_certificate_serial(serial)
    if main_index is None:
        return jsonify({"error": "Invalid certificate serial"}), 400
    row = (
        db.session.query(ITCBirthCertificate)
        .filter(
            (ITCBirthCertificate.certificate_serial == serial.upper())
            | (ITCBirthCertificate.main_index == main_index)
        )
        .first()
    )
    if not row:
        return jsonify({"error": "Birth certificate not found"}), 404
    return jsonify(row.to_detail())


@economic_history_bp.route("/api/economic-history/birth-certificates/by-serial/<path:serial>/inclusion-proof")
def birth_certificate_inclusion_proof_by_serial(serial: str):
    main_index = parse_certificate_serial(serial)
    if main_index is None:
        return jsonify({"error": "Invalid certificate serial"}), 400
    row = (
        db.session.query(ITCBirthCertificate)
        .filter(
            (ITCBirthCertificate.certificate_serial == serial.upper())
            | (ITCBirthCertificate.main_index == main_index)
        )
        .first()
    )
    if not row:
        return jsonify({"error": "Birth certificate not found"}), 404
    return jsonify(build_certificate_inclusion_proof(db.session, row.id))


@economic_history_bp.route("/api/economic-history/birth-certificates/<int:certificate_id>/replay")
def replay_birth_certificate(certificate_id: int):
    row = db.session.get(ITCBirthCertificate, certificate_id)
    if not row:
        return jsonify({"error": "Birth certificate not found"}), 404

    manifest = row.manifest_json or {}
    recomputed_hash = compute_birth_certificate_hash(manifest)
    main_block = db.session.get(I3MainBlock, row.main_block_id)
    i3_blocks = []
    if main_block and main_block.i3_block_ids:
        ids = main_block.i3_block_ids
        if isinstance(ids, str):
            try:
                ids = json.loads(ids)
            except (TypeError, ValueError, json.JSONDecodeError):
                ids = []
        if ids:
            i3_blocks = (
                db.session.query(I3Block)
                .filter(I3Block.id.in_([int(x) for x in ids]))
                .order_by(I3Block.block_index.asc())
                .all()
            )

    return jsonify(
        {
            "certificate_id": row.id,
            "main_index": row.main_index,
            "stored_snapshot_hash": row.snapshot_hash,
            "recomputed_snapshot_hash": recomputed_hash,
            "snapshot_valid": row.snapshot_hash == recomputed_hash,
            "stored_mainblock_hash": row.mainblock_hash,
            "current_mainblock_hash": getattr(main_block, "hash", None),
            "mainblock_valid": row.mainblock_hash == getattr(main_block, "hash", None),
            "replay_hash": row.replay_hash,
            "i3_block_hashes": [blk.hash for blk in i3_blocks],
            "state_transition": {
                "state_before": row.state_before_json,
                "operations": row.operations_json,
                "state_after": row.state_after_json,
                "invariant_ok": (manifest.get("state_transition") or {}).get("invariant_ok"),
            },
        }
    )


@economic_history_bp.route("/api/economic-history/chunks/<string:role>/<int:chunk_index>")
def get_chunk_identity(role: str, chunk_index: int):
    user_id = request.args.get("user_id", type=int)
    query = db.session.query(IX3ChunkRecord).filter_by(role=role, chunk_index=chunk_index)
    if user_id is not None:
        query = query.filter_by(user_id=user_id)
    row = query.first()
    if not row:
        return jsonify({"error": "Chunk not found"}), 404
    return jsonify(
        {
            "id": row.id,
            "role": row.role,
            "user_id": row.user_id,
            "chunk_index": row.chunk_index,
            "event_count": row.event_count,
            "chunk_hash": row.chunk_hash,
            "previous_chunk_hash": row.previous_chunk_hash,
            "interaction_hashes": row.interaction_hashes_json or [],
            "proof_ref": row.proof_ref,
            "totals": {
                "mccc": str(row.totals_mccc or 0),
                "fuel": str(row.totals_fuel or 0),
                "gas": str(row.totals_gas or 0),
            },
            "state_transition": {
                "state_before": row.state_before_json,
                "operations": row.operations_json,
                "state_after": row.state_after_json,
            },
            "created_at": row.created_at.isoformat() if row.created_at else None,
        }
    )


@economic_history_bp.route("/api/economic-history/timeline")
def economic_timeline():
    start_index = request.args.get("from_main", type=int)
    end_index = request.args.get("to_main", type=int)
    query = db.session.query(ITCBirthCertificate)
    if start_index is not None:
        query = query.filter(ITCBirthCertificate.main_index >= start_index)
    if end_index is not None:
        query = query.filter(ITCBirthCertificate.main_index <= end_index)
    rows = query.order_by(ITCBirthCertificate.main_index.asc()).all()
    return jsonify(
        {
            "timeline": [
                {
                    "certificate_id": row.id,
                    "certificate_serial": row.certificate_serial,
                    "certificate_number": row.certificate_number,
                    "main_index": row.main_index,
                    "born_at": (row.manifest_json or {}).get("born_at"),
                    "snapshot_hash": row.snapshot_hash,
                    "lineage": (row.manifest_json or {}).get("lineage"),
                    "triad": (row.manifest_json or {}).get("triad"),
                }
                for row in rows
            ],
            "count": len(rows),
        }
    )


@economic_history_bp.route("/api/economic-history/backfill", methods=["POST"])
@login_required
def backfill_birth_certificates():
    """Issue birth certificates for main blocks that predate this feature."""
    limit = request.args.get("limit", type=int) or 50
    existing_ids = {
        row[0]
        for row in db.session.query(ITCBirthCertificate.main_block_id).all()
        if row[0]
    }
    query = db.session.query(I3MainBlock).order_by(I3MainBlock.main_index.asc())
    if existing_ids:
        query = query.filter(~I3MainBlock.id.in_(existing_ids))
    mains = query.limit(limit).all()
    issued = []
    for main_block in mains:
        try:
            cert = issue_birth_certificate(db.session, main_block)
            if cert:
                issued.append(cert.certificate_number)
        except Exception as exc:
            logger.exception("Birth certificate backfill failed for main %s: %s", main_block.id, exc)
            db.session.rollback()
    db.session.commit()
    return jsonify({"issued": issued, "count": len(issued)})


@economic_history_bp.route("/economic-history/birth-certificates", strict_slashes=False)
@login_required
def birth_certificates_gallery():
    page = request.args.get("page", type=int) or 1
    per_page = 24
    query = db.session.query(ITCBirthCertificate)
    rows, meta = _paginate(query, page, per_page)
    return render_template(
        "economic_history/birth_certificates.html",
        title="ITC Birth Certificates",
        certificates=[row.to_summary() for row in rows],
        pagination=meta,
    )


@economic_history_bp.route(
    "/economic-history/birth-certificates/<int:certificate_id>", strict_slashes=False
)
@login_required
def birth_certificate_detail(certificate_id: int):
    row = db.session.get(ITCBirthCertificate, certificate_id)
    if not row:
        return render_template(
            "economic_history/birth_certificate_detail.html",
            title="Birth Certificate",
            certificate=None,
            not_found=True,
        ), 404
    return render_template(
        "economic_history/birth_certificate_detail.html",
        title=f"{row.certificate_serial or 'ITC Birth Certificate'} · #{row.certificate_number}",
        certificate=row.to_detail(),
        not_found=False,
    )


@economic_history_bp.route("/economic-history/protocol-twin", strict_slashes=False)
@login_required
def protocol_twin_page():
    baseline = collect_live_baseline(db.session)
    presets = preset_scenarios(baseline)
    return render_template(
        "economic_history/protocol_twin.html",
        title="Protocol Digital Twin",
        baseline=baseline,
        presets=presets,
    )


@economic_history_bp.route("/api/economic-history/protocol-twin/baseline")
def protocol_twin_baseline():
    return jsonify(collect_live_baseline(db.session))


@economic_history_bp.route("/api/economic-history/protocol-twin/simulate", methods=["POST"])
def protocol_twin_simulate():
    payload = request.get_json(silent=True) or {}
    baseline = collect_live_baseline(db.session)

    scenarios_payload = payload.get("scenarios")
    if scenarios_payload:
        scenarios = [
            ScenarioInput(
                users=int(item.get("users", baseline.get("users", 1000))),
                listening_minutes_per_day=float(item.get("listening_minutes_per_day", 45)),
                interactions_per_user_per_day=float(item.get("interactions_per_user_per_day", 1)),
                tracks_per_day=float(item.get("tracks_per_day", 0)),
                creators_per_day=float(item.get("creators_per_day", 0)),
                horizon_days=int(item.get("horizon_days", 365)),
                holder_itc=float(item.get("holder_itc", 0)),
            )
            for item in scenarios_payload
        ]
        return jsonify(compare_scenarios(baseline, scenarios))

    scenario = ScenarioInput(
        users=int(payload.get("users", baseline.get("users", 1000))),
        listening_minutes_per_day=float(payload.get("listening_minutes_per_day", 45)),
        interactions_per_user_per_day=float(payload.get("interactions_per_user_per_day", 1)),
        tracks_per_day=float(payload.get("tracks_per_day", 0)),
        creators_per_day=float(payload.get("creators_per_day", 0)),
        horizon_days=int(payload.get("horizon_days", 365)),
        holder_itc=float(payload.get("holder_itc", 0)),
    )
    return jsonify(
        {
            "baseline": baseline,
            "scenario": simulate_scenario(baseline, scenario),
        }
    )


@economic_history_bp.route("/api/economic-history/protocol-twin/presets")
def protocol_twin_presets():
    baseline = collect_live_baseline(db.session)
    return jsonify(preset_scenarios(baseline))


@economic_history_bp.route("/api/economic-history/protocol-twin/next-settlement")
def protocol_twin_next_settlement():
    baseline = collect_live_baseline(db.session)
    return jsonify(project_next_settlement_epoch(baseline))


@economic_history_bp.route("/api/economic-history/settlements/<int:epoch_id>/summary")
def settlement_epoch_summary(epoch_id: int):
    payload = build_settlement_epoch_summary(db.session, epoch_id)
    if payload.get("error"):
        return jsonify(payload), 404
    return jsonify(payload)


@economic_history_bp.route("/economic-history/settlements", strict_slashes=False)
@login_required
def settlements_gallery():
    rows = (
        db.session.query(EthereumSettlementEpoch)
        .order_by(EthereumSettlementEpoch.epoch_index.desc())
        .limit(100)
        .all()
    )
    today = today_berlin()
    current_idx = epoch_index_for_day(today)
    start, end = epoch_bounds(current_idx)
    end_inclusive = end - timedelta(days=1)
    baseline = collect_live_baseline(db.session)
    next_epoch = project_next_settlement_epoch(baseline)
    return render_template(
        "economic_history/settlements.html",
        title="31-Day Ethereum Settlements",
        settlements=[row.to_summary() for row in rows],
        epoch_days=SETTLEMENT_EPOCH_DAYS,
        current_epoch=current_idx,
        current_epoch_start=start.isoformat(),
        current_epoch_end=end.isoformat(),
        current_epoch_end_inclusive=end_inclusive.isoformat(),
        next_settlement_in_days=max(0, (end - today).days),
        next_epoch=next_epoch,
    )


@economic_history_bp.route("/economic-history/settlements/<int:epoch_id>", strict_slashes=False)
@login_required
def settlement_detail(epoch_id: int):
    row = db.session.get(EthereumSettlementEpoch, epoch_id)
    if not row:
        return render_template(
            "economic_history/settlement_detail.html",
            title="Settlement",
            settlement=None,
            not_found=True,
        ), 404
    return render_template(
        "economic_history/settlement_detail.html",
        title=f"Settlement Epoch #{row.epoch_index}",
        settlement=row.to_detail(),
        not_found=False,
    )


@economic_history_bp.route("/api/economic-history/settlements")
def list_settlements():
    rows = (
        db.session.query(EthereumSettlementEpoch)
        .order_by(EthereumSettlementEpoch.epoch_index.desc())
        .all()
    )
    return jsonify({"settlements": [row.to_summary() for row in rows], "epoch_days": SETTLEMENT_EPOCH_DAYS})


@economic_history_bp.route("/api/economic-history/settlements/run", methods=["POST"])
@login_required
def run_settlements_api():
    anchor = request.args.get("anchor", "1") != "0"
    settled = run_due_settlements(db.session, anchor=anchor)
    db.session.commit()
    return jsonify({"settled_epochs": settled, "count": len(settled)})


@economic_history_bp.route("/api/economic-history/settlements/<int:epoch_id>/anchor", methods=["POST"])
@login_required
def anchor_settlement_api(epoch_id: int):
    result = retry_ethereum_anchor(db.session, epoch_id)
    db.session.commit()
    if result.get("error"):
        return jsonify(result), 404
    return jsonify(result)


@economic_history_bp.route("/api/economic-history/settlements/status")
def settlement_status():
    today = today_berlin()
    current_idx = epoch_index_for_day(today)
    start, end = epoch_bounds(current_idx)
    latest_done = completed_epoch_index(today)
    pending_count = (
        db.session.query(ITCBirthCertificate)
        .filter(ITCBirthCertificate.settlement_epoch_id.is_(None))
        .count()
    )
    baseline = collect_live_baseline(db.session)
    return jsonify(
        {
            "epoch_days": SETTLEMENT_EPOCH_DAYS,
            "current_epoch_index": current_idx,
            "current_epoch_start": start.isoformat(),
            "current_epoch_end": end.isoformat(),
            "current_epoch_end_inclusive": (end - timedelta(days=1)).isoformat(),
            "latest_completed_epoch": latest_done,
            "next_settlement_in_days": max(0, (end - today).days),
            "pending_certificates": pending_count,
            "next_epoch_projection": project_next_settlement_epoch(baseline),
        }
    )
